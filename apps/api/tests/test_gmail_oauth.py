"""Connect Gmail OAuth (send-only): flow, storage, sending, fallback.

Google endpoints are mocked at the httpx layer — no real credentials.
"""
import base64
from datetime import datetime, timedelta
from urllib.parse import parse_qs, urlparse

import httpx
import jwt
import pytest

from app.core.security import get_secret_manager
from app.core.settings import get_settings
from app.db.models import Campaign, CampaignStatus, Lead, LeadStatus, User
from app.services import gmail_oauth, send_engine
from app.services.users import user_dict
from tests.conftest import make_verified_user, register_user

SEND_SCOPE = "https://www.googleapis.com/auth/gmail.send"


class FakeResponse:
    def __init__(self, status_code=200, payload=None):
        self.status_code = status_code
        self._payload = payload or {}

    def json(self):
        return self._payload


@pytest.fixture()
def google_configured(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "google_client_id", "test-client-id")
    monkeypatch.setattr(settings, "google_client_secret", "test-client-secret")
    monkeypatch.setattr(settings, "google_redirect_uri", "")
    monkeypatch.setattr(settings, "app_url", "http://localhost:3000")
    return settings


@pytest.fixture()
def google_http(monkeypatch):
    """Programmable fake for Google's token/userinfo/revoke/send endpoints."""
    calls = {"post": [], "get": []}
    handlers = {
        "token": lambda data: FakeResponse(200, {
            "access_token": "ya29.access",
            "refresh_token": "1//refresh-token",
            "expires_in": 3600,
            "scope": f"openid email {SEND_SCOPE}",
            "token_type": "Bearer",
        }),
        "userinfo": lambda headers: FakeResponse(200, {"email": "priyam@gmail.com", "email_verified": True}),
        "revoke": lambda data: FakeResponse(200, {}),
        "send": lambda payload, headers: FakeResponse(200, {"id": "msg-1"}),
    }

    def fake_post(url, data=None, json=None, headers=None, timeout=None):
        calls["post"].append({"url": url, "data": data, "json": json, "headers": headers})
        if url == gmail_oauth.TOKEN_URL:
            return handlers["token"](data)
        if url == gmail_oauth.REVOKE_URL:
            return handlers["revoke"](data)
        if url == gmail_oauth.SEND_URL:
            return handlers["send"](json, headers)
        raise AssertionError(f"unexpected POST {url}")

    def fake_get(url, headers=None, timeout=None):
        calls["get"].append({"url": url, "headers": headers})
        if url == gmail_oauth.USERINFO_URL:
            return handlers["userinfo"](headers)
        raise AssertionError(f"unexpected GET {url}")

    monkeypatch.setattr(gmail_oauth.httpx, "post", fake_post)
    monkeypatch.setattr(gmail_oauth.httpx, "get", fake_get)
    return {"calls": calls, "handlers": handlers}


def _auth_headers(client, email="oauth@example.com"):
    response = register_user(client, email=email)
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _connect_oauth_user(db, email="sender@example.com", **overrides):
    sm = get_secret_manager()
    defaults = {
        "gmail_password": None,
        "gmail_oauth_email": email,
        "gmail_oauth_refresh_token": sm.encrypt("1//refresh-token"),
        "gmail_oauth_access_token": sm.encrypt("ya29.cached"),
        "gmail_oauth_access_token_expires_at": datetime.utcnow() + timedelta(minutes=30),
        "gmail_oauth_scopes": f"openid email {SEND_SCOPE}",
        "gmail_oauth_connected_at": datetime.utcnow(),
    }
    defaults.update(overrides)
    return make_verified_user(db, email=email, **defaults)


# ── Disabled-safe ─────────────────────────────────────────────────────

def test_connect_disabled_when_unconfigured(client):
    headers = _auth_headers(client)
    status = client.get("/api/integrations/gmail/status", headers=headers)
    assert status.status_code == 200
    assert status.json()["configured"] is False
    assert status.json()["connected"] is False

    response = client.post("/api/integrations/gmail/connect", json={}, headers=headers)
    assert response.status_code == 503
    assert response.json()["detail"]["reason"] == "gmail_oauth_not_configured"


# ── Authorization URL + callback ──────────────────────────────────────

def test_authorization_url_is_send_only_with_pkce(client, google_configured):
    headers = _auth_headers(client)
    response = client.post(
        "/api/integrations/gmail/connect", json={"return_to": "onboarding"}, headers=headers
    )
    assert response.status_code == 200
    params = parse_qs(urlparse(response.json()["authorization_url"]).query)
    assert params["scope"] == [f"openid email {SEND_SCOPE}"]
    assert params["access_type"] == ["offline"]
    assert params["prompt"] == ["consent"]
    assert params["code_challenge_method"] == ["S256"]
    assert params["redirect_uri"] == [
        "http://localhost:3000/api/proxy/api/integrations/gmail/callback"
    ]
    # state is signed, user-bound, and does not leak the PKCE verifier
    state = params["state"][0]
    payload = jwt.decode(state, get_settings().jwt_secret, algorithms=["HS256"])
    assert payload["purpose"] == "gmail_oauth"
    assert payload["return_to"] == "onboarding"
    assert payload["pkce"].startswith("enc:")


def test_callback_stores_encrypted_refresh_token(client, db, google_configured, google_http):
    headers = _auth_headers(client)
    connect = client.post("/api/integrations/gmail/connect", json={}, headers=headers)
    state = parse_qs(urlparse(connect.json()["authorization_url"]).query)["state"][0]

    response = client.get(
        "/api/integrations/gmail/callback",
        params={"code": "auth-code", "state": state},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert response.headers["location"] == "http://localhost:3000/settings?gmail=connected"

    user = db.query(User).filter_by(email="oauth@example.com").one()
    assert user.gmail_oauth_email == "priyam@gmail.com"
    assert user.sender_email == "priyam@gmail.com"
    assert user.gmail_oauth_refresh_token.startswith("enc:")
    assert "1//refresh-token" not in user.gmail_oauth_refresh_token
    assert get_secret_manager().decrypt(user.gmail_oauth_refresh_token) == "1//refresh-token"

    me = client.get("/api/auth/me", headers=headers)
    assert me.json()["has_gmail_oauth"] is True
    assert me.json()["gmail_oauth_email"] == "priyam@gmail.com"
    assert "refresh-token" not in me.text  # tokens never leave the API
    assert "gmail_connection" not in me.json()["missing_setup"]


def test_callback_rejects_tampered_and_expired_state(client, google_configured, google_http):
    headers = _auth_headers(client)
    connect = client.post("/api/integrations/gmail/connect", json={}, headers=headers)
    state = parse_qs(urlparse(connect.json()["authorization_url"]).query)["state"][0]

    tampered = client.get(
        "/api/integrations/gmail/callback",
        params={"code": "x", "state": state + "tamper"},
        follow_redirects=False,
    )
    assert "gmail=error&reason=state_invalid" in tampered.headers["location"]

    expired = jwt.encode(
        {"sub": "whoever", "purpose": "gmail_oauth", "exp": datetime.utcnow() - timedelta(minutes=1)},
        get_settings().jwt_secret,
        algorithm="HS256",
    )
    response = client.get(
        "/api/integrations/gmail/callback",
        params={"code": "x", "state": expired},
        follow_redirects=False,
    )
    assert "reason=state_expired" in response.headers["location"]
    assert google_http["calls"]["post"] == []  # never reached Google


def test_callback_access_denied_and_scope_not_granted(client, db, google_configured, google_http):
    headers = _auth_headers(client)
    connect = client.post("/api/integrations/gmail/connect", json={}, headers=headers)
    state = parse_qs(urlparse(connect.json()["authorization_url"]).query)["state"][0]

    denied = client.get(
        "/api/integrations/gmail/callback",
        params={"error": "access_denied", "state": state},
        follow_redirects=False,
    )
    assert "reason=access_denied" in denied.headers["location"]

    google_http["handlers"]["token"] = lambda data: FakeResponse(200, {
        "access_token": "ya29.access", "refresh_token": "1//r", "expires_in": 3600,
        "scope": "openid email",  # user unchecked the send permission
    })
    connect = client.post("/api/integrations/gmail/connect", json={}, headers=headers)
    state = parse_qs(urlparse(connect.json()["authorization_url"]).query)["state"][0]
    response = client.get(
        "/api/integrations/gmail/callback",
        params={"code": "auth-code", "state": state},
        follow_redirects=False,
    )
    assert "reason=scope_not_granted" in response.headers["location"]
    user = db.query(User).filter_by(email="oauth@example.com").one()
    assert not user.gmail_oauth_refresh_token


def test_reconnect_without_new_refresh_token_keeps_existing(db, google_configured, google_http):
    user = _connect_oauth_user(db, email="priyam@gmail.com")
    gmail_oauth.store_connection(
        db,
        user,
        {"access_token": "ya29.new", "expires_in": 3600, "scope": f"openid email {SEND_SCOPE}"},
        {"email": "priyam@gmail.com"},
    )
    assert get_secret_manager().decrypt(user.gmail_oauth_refresh_token) == "1//refresh-token"
    assert get_secret_manager().decrypt(user.gmail_oauth_access_token) == "ya29.new"


def test_disconnect_revokes_and_clears(client, db, google_configured, google_http):
    headers = _auth_headers(client)
    connect = client.post("/api/integrations/gmail/connect", json={}, headers=headers)
    state = parse_qs(urlparse(connect.json()["authorization_url"]).query)["state"][0]
    client.get("/api/integrations/gmail/callback", params={"code": "c", "state": state},
               follow_redirects=False)

    response = client.post("/api/integrations/gmail/disconnect", headers=headers)
    assert response.status_code == 200
    assert response.json()["connected"] is False
    assert response.json()["revoked_at_google"] is True
    revoke_calls = [c for c in google_http["calls"]["post"] if c["url"] == gmail_oauth.REVOKE_URL]
    assert revoke_calls and revoke_calls[0]["data"]["token"] == "1//refresh-token"

    db.expire_all()
    user = db.query(User).filter_by(email="oauth@example.com").one()
    assert user.gmail_oauth_refresh_token is None
    assert user.gmail_oauth_email is None


# ── Sending ───────────────────────────────────────────────────────────

def test_send_via_gmail_api_preserves_headers(db, google_configured, google_http):
    user = _connect_oauth_user(db)
    ok, err = gmail_oauth.send_via_gmail_api(
        db, user, "lead@example.com", "Hello", "Body\n\n--\nSent by Sender.",
        "https://app.example/api/proxy/api/unsubscribe?token=abc",
    )
    assert (ok, err) == (True, None)
    send_call = [c for c in google_http["calls"]["post"] if c["url"] == gmail_oauth.SEND_URL][0]
    raw = base64.urlsafe_b64decode(send_call["json"]["raw"]).decode()
    assert "From: sender@example.com" in raw
    assert "To: lead@example.com" in raw
    assert "Subject: Hello" in raw
    assert "List-Unsubscribe: <https://app.example/api/proxy/api/unsubscribe?token=abc>" in raw
    assert "List-Unsubscribe-Post: List-Unsubscribe=One-Click" in raw
    assert "Sent by Sender." in raw
    assert send_call["headers"]["Authorization"] == "Bearer ya29.cached"


def test_send_refreshes_access_token_on_401_once(db, google_configured, google_http):
    user = _connect_oauth_user(db)
    attempts = {"count": 0}

    def flaky_send(payload, headers):
        attempts["count"] += 1
        if attempts["count"] == 1:
            return FakeResponse(401, {"error": {"status": "UNAUTHENTICATED", "message": "bad token"}})
        assert headers["Authorization"] == "Bearer ya29.access"  # refreshed token
        return FakeResponse(200, {"id": "msg-2"})

    google_http["handlers"]["send"] = flaky_send
    ok, err = gmail_oauth.send_via_gmail_api(db, user, "lead@example.com", "Hi", "Body")
    assert (ok, err) == (True, None)
    assert attempts["count"] == 2


def test_invalid_grant_clears_connection_and_asks_reconnect(db, google_configured, google_http):
    user = _connect_oauth_user(
        db, gmail_oauth_access_token=None, gmail_oauth_access_token_expires_at=None
    )
    google_http["handlers"]["token"] = lambda data: FakeResponse(
        400, {"error": "invalid_grant", "error_description": "Token has been expired or revoked."}
    )
    ok, err = gmail_oauth.send_via_gmail_api(db, user, "lead@example.com", "Hi", "Body")
    assert ok is False
    assert err.startswith("gmail_reconnect_required")
    db.expire_all()
    refreshed = db.get(User, user.id)
    assert refreshed.gmail_oauth_refresh_token is None
    assert refreshed.gmail_oauth_email == "sender@example.com"  # kept for reconnect UX


def test_ambiguous_timeout_keeps_lead_claimed(db, monkeypatch, google_configured, google_http):
    user = _connect_oauth_user(db, credits=10)
    campaign = Campaign(user_id=user.id, name="C", emails_per_day=25, status=CampaignStatus.active)
    db.add(campaign)
    db.commit()
    lead = Lead(user_id=user.id, campaign_id=campaign.id, email="lead@example.com", company="Co")
    db.add(lead)
    db.commit()

    monkeypatch.setattr(send_engine, "generate_email_for_lead", lambda lead, user: ("S", "B"))

    def timeout_send(payload, headers):
        raise httpx.ReadTimeout("timed out")

    google_http["handlers"]["send"] = timeout_send
    result = send_engine.run_campaign_batch(db, user.id, campaign.id, pace_seconds=0)
    assert result["sent"] == 0 and result["failed"] == 1

    db.expire_all()
    # Claim kept: a later batch must not email this lead again.
    assert db.get(Lead, lead.id).status == LeadStatus.sent
    assert db.get(User, user.id).credits == 10  # not charged for unknown delivery
    again = send_engine.run_campaign_batch(db, user.id, campaign.id, pace_seconds=0)
    assert again["sent"] == 0


# ── Fallback selection ────────────────────────────────────────────────

def test_oauth_preferred_and_app_password_fallback(db, monkeypatch, google_configured, google_http):
    smtp_calls = []
    monkeypatch.setattr(
        send_engine, "send_smtp",
        lambda user, to, subject, body, lu=None: smtp_calls.append(to) or (True, None),
    )

    # OAuth connected -> Gmail API, SMTP untouched
    user = _connect_oauth_user(db)
    assert send_engine.send_email(db, user, "a@example.com", "S", "B") == (True, None)
    assert smtp_calls == []

    # App-password only -> SMTP
    legacy = make_verified_user(db, email="legacy@example.com")
    assert send_engine.send_email(db, legacy, "b@example.com", "S", "B") == (True, None)
    assert smtp_calls == ["b@example.com"]

    # OAuth broken (reconnect required) + app password present -> safe fallback
    both = _connect_oauth_user(
        db, email="both@example.com",
        gmail_password=get_secret_manager().encrypt("app-password"),
        gmail_oauth_access_token=None, gmail_oauth_access_token_expires_at=None,
    )
    google_http["handlers"]["token"] = lambda data: FakeResponse(400, {"error": "invalid_grant"})
    assert send_engine.send_email(db, both, "c@example.com", "S", "B") == (True, None)
    assert smtp_calls == ["b@example.com", "c@example.com"]


def test_campaign_send_now_accepts_oauth_only(client, db, monkeypatch, google_configured):
    headers = _auth_headers(client)
    user = db.query(User).filter_by(email="oauth@example.com").one()
    sm = get_secret_manager()
    user.email_verified_at = datetime.utcnow()
    user.sender_name = "Sender"
    user.sender_email = "priyam@gmail.com"
    user.gmail_oauth_email = "priyam@gmail.com"
    user.gmail_oauth_refresh_token = sm.encrypt("1//refresh-token")
    user.credits = 10
    campaign = Campaign(user_id=user.id, name="C", emails_per_day=5, status=CampaignStatus.active)
    db.add(campaign)
    db.commit()
    db.add(Lead(user_id=user.id, campaign_id=campaign.id, email="lead@example.com", company="Co"))
    db.commit()

    monkeypatch.setattr(send_engine, "run_campaign_batch", lambda *a, **k: {"sent": 0})
    response = client.post(f"/api/campaigns/{campaign.id}/send-now", headers=headers)
    assert response.status_code == 200, response.text


def test_reply_check_honest_for_oauth_only(client, db, google_configured):
    headers = _auth_headers(client)
    user = db.query(User).filter_by(email="oauth@example.com").one()
    user.plan_key = "business_growth_explorer"  # entitled to reply checks
    user.gmail_oauth_email = "priyam@gmail.com"
    user.gmail_oauth_refresh_token = get_secret_manager().encrypt("1//refresh-token")
    db.commit()

    response = client.post("/api/emails/check-replies", headers=headers)
    assert response.status_code == 409
    assert response.json()["detail"]["reason"] == "reply_detection_unavailable"
    assert send_engine.check_replies(db, user) == 0  # no crash, honest no-op


def test_user_dict_oauth_fields_and_missing_setup(db):
    user = _connect_oauth_user(db)
    payload = user_dict(user)
    assert payload["has_gmail_oauth"] is True
    assert payload["gmail_oauth_email"] == "sender@example.com"
    assert payload["gmail_reply_detection_available"] is False
    assert "gmail_connection" not in payload["missing_setup"]
    assert "refresh-token" not in str(payload)
