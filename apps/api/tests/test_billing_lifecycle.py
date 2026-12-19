"""Billing lifecycle + completion-pass regressions.

Covers: free credits must not refill on every request, monthly allowance
rollover, paid-plan expiry downgrade, vertical-switch farming, upgrade
semantics (keep top-up credits, reset lead usage), analytics sent/reply
math, one-click unsubscribe POST, and campaign deletion detaching leads.
"""
import base64
import hashlib
import hmac
import json
import time
from datetime import datetime, timedelta

from app.core.unsubscribe_tokens import make_unsubscribe_token
from app.db.models import Campaign, EmailLog, Lead, LeadStatus, Payment, PlanType, User
from app.services.send_engine import is_suppressed
from app.services.users import ensure_product_profile
from tests.conftest import make_verified_user, register_user

SECRET = "test_webhook_secret"


def _auth(response) -> dict:
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_free_credits_do_not_refill_on_every_request(client, db, mailbox):
    reg = register_user(client)  # business_growth free: 60 credits
    headers = _auth(reg)
    user = db.query(User).filter_by(email="user@example.com").one()
    assert user.credits == 60

    user.credits = 5  # simulate sends
    db.commit()

    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["credits"] == 5  # not silently topped back up to 60


def test_monthly_allowance_rollover_resets_usage(db):
    user = make_verified_user(
        db,
        plan=PlanType.free,
        plan_key="business_growth_starter",
        credits=3,
        leads_quota=160,
        leads_used=150,
        billing_period_start=datetime.utcnow() - timedelta(days=31),
    )
    ensure_product_profile(user, db)
    db.refresh(user)
    assert user.leads_used == 0
    assert user.credits == 60  # topped up to the free allowance, once
    assert user.billing_period_start > datetime.utcnow() - timedelta(days=1)


def test_expired_paid_plan_downgrades_to_free(db):
    user = make_verified_user(
        db,
        plan=PlanType.pro,
        plan_key="business_growth_explorer",
        credits=120,
        leads_quota=500,
        leads_used=400,
        subscription_end=datetime.utcnow() - timedelta(days=1),
        billing_period_start=datetime.utcnow() - timedelta(days=33),
    )
    ensure_product_profile(user, db)
    db.refresh(user)
    assert user.plan == PlanType.free
    assert user.plan_key == "business_growth_starter"
    assert user.leads_quota == 160
    assert user.leads_used == 0
    assert user.subscription_end is None
    assert user.credits == 120  # already-granted credits are kept


def test_vertical_switch_does_not_refill_credits(client, db, mailbox):
    reg = register_user(client)
    headers = _auth(reg)
    user = db.query(User).filter_by(email="user@example.com").one()
    user.credits = 2
    user.leads_used = 100
    db.commit()

    for vertical in ("agency", "business_growth", "recruiter"):
        resp = client.patch("/api/auth/profile", headers=headers, json={"vertical": vertical})
        assert resp.status_code == 200, resp.text
        assert resp.json()["user"]["credits"] == 2
        assert resp.json()["user"]["leads_used"] == 100


def _signed(raw: str) -> dict:
    ts = str(int(time.time()))
    sig = base64.b64encode(
        hmac.new(SECRET.encode(), f"{ts}{raw}".encode(), hashlib.sha256).digest()
    ).decode()
    return {"x-webhook-signature": sig, "x-webhook-timestamp": ts, "content-type": "application/json"}


def test_upgrade_keeps_topup_credits_and_resets_lead_usage(client, db):
    user = make_verified_user(db, credits=900, leads_used=150, leads_quota=150)
    db.add(
        Payment(
            user_id=user.id, amount=999.0, currency="INR",
            plan="business_growth_explorer", payment_type="subscription",
            provider="cashfree", provider_id="RF_UPGRADE_1", status="pending",
        )
    )
    db.commit()

    raw = json.dumps({"data": {"order": {
        "order_id": "RF_UPGRADE_1", "order_status": "PAID", "order_amount": 999.0,
    }}})
    assert client.post("/api/payments/webhook", content=raw, headers=_signed(raw)).status_code == 200

    db.expire_all()
    refreshed = db.get(User, user.id)
    assert refreshed.plan == PlanType.pro
    assert refreshed.credits == 900  # top-ups not wiped by the plan grant (250)
    assert refreshed.leads_used == 0  # fresh paid window
    assert refreshed.subscription_end > datetime.utcnow() + timedelta(days=30)


def test_webhook_amount_mismatch_does_not_upgrade(client, db):
    user = make_verified_user(db)
    db.add(
        Payment(
            user_id=user.id, amount=999.0, currency="INR",
            plan="business_growth_explorer", payment_type="subscription",
            provider="cashfree", provider_id="RF_MISMATCH_1", status="pending",
        )
    )
    db.commit()

    raw = json.dumps({"data": {"order": {
        "order_id": "RF_MISMATCH_1", "order_status": "PAID", "order_amount": 1.0,
    }}})
    assert client.post("/api/payments/webhook", content=raw, headers=_signed(raw)).status_code == 200

    db.expire_all()
    assert db.get(User, user.id).plan != PlanType.pro
    assert db.query(Payment).filter_by(provider_id="RF_MISMATCH_1").one().status == "pending"


def test_analytics_sent_includes_replied_and_daily_counts_only_sent(client, db, mailbox):
    reg = register_user(client)
    headers = _auth(reg)
    user = db.query(User).filter_by(email="user@example.com").one()
    now = datetime.utcnow()
    db.add_all([
        Lead(user_id=user.id, email="a@x.co", status=LeadStatus.replied,
             replied=True, sent_date=now),
        Lead(user_id=user.id, email="b@x.co", status=LeadStatus.sent, sent_date=now),
        EmailLog(user_id=user.id, to_email="a@x.co", subject="s", body="b", status="sent"),
        EmailLog(user_id=user.id, to_email="b@x.co", subject="s", body="b", status="sent"),
        EmailLog(user_id=user.id, to_email="c@x.co", subject="s", body="b", status="failed"),
    ])
    db.commit()

    body = client.get("/api/analytics/overview", headers=headers).json()
    assert body["sent"] == 2
    assert body["replied"] == 1
    assert body["reply_rate"] == 50.0
    assert sum(day["count"] for day in body["daily_sends"]) == 2


def test_one_click_unsubscribe_post_with_query_token(client, db):
    user = make_verified_user(db)
    lead = Lead(user_id=user.id, email="target@example.com", company="X")
    db.add(lead)
    db.commit()

    token = make_unsubscribe_token(user.id, "target@example.com")
    # RFC 8058: mail client POSTs form data to the URL; token rides the query.
    response = client.post(
        f"/api/unsubscribe?token={token}",
        content="List-Unsubscribe=One-Click",
        headers={"content-type": "application/x-www-form-urlencoded"},
    )
    assert response.status_code == 200, response.text
    db.expire_all()
    assert is_suppressed(db, user.id, "target@example.com")
    assert db.get(Lead, lead.id).status == LeadStatus.unsubscribed


def test_delete_campaign_detaches_leads(client, db, mailbox):
    reg = register_user(client)
    headers = _auth(reg)
    user = db.query(User).filter_by(email="user@example.com").one()
    campaign = client.post("/api/campaigns/", headers=headers, json={"name": "C1"}).json()
    lead = Lead(user_id=user.id, email="keep@x.co", campaign_id=campaign["id"])
    db.add(lead)
    db.commit()

    deleted = client.delete(f"/api/campaigns/{campaign['id']}", headers=headers)
    assert deleted.status_code == 200, deleted.text
    db.expire_all()
    kept = db.get(Lead, lead.id)
    assert kept is not None
    assert kept.campaign_id is None
    assert db.get(Campaign, campaign["id"]) is None
