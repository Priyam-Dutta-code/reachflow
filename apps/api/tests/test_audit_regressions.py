"""Regressions from the 2026-12-20 backend audit (critical findings)."""
from datetime import datetime, timedelta

from app.db.models import Campaign, CampaignStatus, Lead, LeadStatus, Payment, PlanType
from app.services import send_engine
from app.services.send_engine import run_campaign_batch
from app.services.users import update_sensitive_fields
from tests.conftest import make_verified_user


def test_same_vertical_profile_save_never_changes_plan(db):
    user = make_verified_user(
        db, plan=PlanType.agency, plan_key="business_growth_engine", leads_quota=2500
    )
    update_sensitive_fields(user, {"vertical": "business_growth"})
    assert user.plan_key == "business_growth_engine"
    assert user.leads_quota == 2500


def test_cross_vertical_switch_never_upgrades(db):
    user = make_verified_user(
        db, vertical="job_seeker", plan=PlanType.pro,
        plan_key="job_seeker_interview", leads_quota=300,
    )
    update_sensitive_fields(user, {"vertical": "recruiter"})
    # ₹499 plan must not become the ₹1,499 recruiter desk plan.
    assert user.plan_key != "recruiter_desk"


def test_blank_secret_does_not_wipe_stored_secret(db):
    user = make_verified_user(db)
    stored = user.gmail_password
    update_sensitive_fields(user, {"gmail_password": "", "groq_api_key": ""})
    assert user.gmail_password == stored
    update_sensitive_fields(user, {"gmail_password": ""}, allow_secret_clear=True)
    assert not user.gmail_password


def test_expired_plan_downgrades_in_cron_send_path(db, monkeypatch):
    user = make_verified_user(
        db, plan=PlanType.pro, plan_key="business_growth_explorer",
        subscription_end=datetime.utcnow() - timedelta(days=1),
    )
    campaign = Campaign(
        user_id=user.id, name="C", emails_per_day=25, status=CampaignStatus.active
    )
    db.add(campaign)
    db.commit()
    monkeypatch.setattr(send_engine, "send_smtp", lambda *a, **k: (True, None))
    monkeypatch.setattr(
        send_engine, "generate_email_for_lead", lambda lead, u: ("S", "B")
    )
    result = run_campaign_batch(db, user.id, campaign.id, pace_seconds=0)
    db.refresh(user)
    assert user.plan == PlanType.free
    assert result["sent"] == 0


def test_paused_campaign_batch_sends_nothing(db, monkeypatch):
    user = make_verified_user(db)
    campaign = Campaign(
        user_id=user.id, name="C", emails_per_day=25, status=CampaignStatus.paused
    )
    db.add(campaign)
    db.commit()
    db.add(Lead(user_id=user.id, campaign_id=campaign.id, email="a@example.com",
                status=LeadStatus.pending))
    db.commit()
    sent = []
    monkeypatch.setattr(
        send_engine, "send_smtp",
        lambda *a, **k: sent.append(a) or (True, None),
    )
    result = run_campaign_batch(db, user.id, campaign.id, pace_seconds=0)
    assert result["reason"] == "campaign_not_active"
    assert sent == []


def test_payment_fulfilment_claim_is_idempotent(db):
    from app.api.routers.payments import _upgrade_user
    from app.services.verticals import get_topup

    user = make_verified_user(db, credits=10)
    db.add(Payment(user_id=user.id, amount=349, plan="business_growth_booster",
                   provider="cashfree", provider_id="order-1", status="pending"))
    db.commit()
    topup = get_topup("business_growth_booster")
    _upgrade_user(user, "business_growth_booster", "topup", topup, "order-1", db)
    credits_after_first = user.credits
    _upgrade_user(user, "business_growth_booster", "topup", topup, "order-1", db)
    assert user.credits == credits_after_first
