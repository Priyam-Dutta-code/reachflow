"""Continue with Google sign-in: flow, account linking, rejection paths.

Google endpoints are mocked at the httpx layer — no real credentials.
The Connect Gmail flow must stay untouched: sign-in requests identity
scopes only and its state cannot be replayed into the Gmail callback
(or vice versa).
"""
from urllib.parse import parse_qs, urlparse

import pytest

from app.core.settings import get_settings
from app.db.models import User
from app.services import gmail_oauth, google_signin
from tests.conftest import register_user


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
    monkeypatch.setattr(settings, "google_signin_redirect_uri_override", "")
    monkeypatch.setattr(settings, "app_url", "http://localhost:3000")
    return settings


@pytest.fixture()
def google_http(monkeypatch):
    """Programmable fake for Google's token/userinfo endpoints."""
    calls = {"post": [], "get": []}
    handlers = {
        "token": lambda data: FakeResponse(200, {
            "access_token": "ya29.access",
            "expires_in": 3600,
            "scope": "openid email profile",
            "token_type": "Bearer",
        }),
        "userinfo": lambda headers: FakeResponse(200, {
            "sub": "google-sub-1",
            "email": "new.user@gmail.com",
            "email_verified": True,
            "name": "New User",
        }),
    }

    def fake_post(url, data=None, json=None, headers=None, timeout=None):
        calls["post"].append({"url": url, "data": data, "json": json})
        if url == gmail_oauth.TOKEN_URL:
            return handlers["token"](data)
        raise AssertionError(f"unexpected POST {url}")

    def fake_get(url, headers=None, timeout=None):
        calls["get"].append({"url": url, "headers": headers})
        if url == gmail_oauth.USERINFO_URL:
            return handlers["userinfo"](headers)
        raise AssertionError(f"unexpected GET {url}")

    monkeypatch.setattr(gmail_oauth.httpx, "post", fake_post)
    monkeypatch.setattr(gmail_oauth.httpx, "get", fake_get)
    return {"calls": calls, "handlers": handlers}


def _start(client, **body):
    response = client.post("/api/auth/google/start", json=body or {"return_to": "login"})
    assert response.status_code == 200, response.text
    url = response.json()["authorization_url"]
    return url, parse_qs(urlparse(url).query)


def _callback(client, state, code="auth-code"):
    return client.get(
        "/api/auth/google/callback",
        params={"code": code, "state": state},
        follow_redirects=False,
    )


def test_start_url_identity_scopes_only(client, google_configured):
    url, params = _start(client, return_to="signup", vertical="business_growth")
    assert url.startswith("https://accounts.google.com/o/oauth2/v2/auth?")
    assert params["scope"] == ["openid email profile"]
    assert "gmail.send" not in params["scope"][0]
    assert params["access_type"] == ["online"]  # no refresh token for sign-in
    assert params["prompt"] == ["select_account"]
    assert params["redirect_uri"] == [
        "http://localhost:3000/api/proxy/api/auth/google/callback"
    ]
    assert params["code_challenge_method"] == ["S256"]


def test_start_disabled_safe_when_not_configured(client, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "google_client_id", "")
    monkeypatch.setattr(settings, "google_client_secret", "")
    status = client.get("/api/auth/google/status")
    assert status.json() == {"configured": False}
    response = client.post("/api/auth/google/start", json={"return_to": "login"})
    assert response.status_code == 503
    assert response.json()["detail"]["reason"] == "google_signin_not_configured"


def test_new_user_created_passwordless_and_session_issued(
    client, db, google_configured, google_http
):
    _, params = _start(client, return_to="signup")
    response = _callback(client, params["state"][0])
    assert response.status_code == 303
    assert response.headers["location"] == "http://localhost:3000/onboarding"
    assert "rf_refresh=" in response.headers.get("set-cookie", "")

    user = db.query(User).filter(User.email == "new.user@gmail.com").one()
    assert user.google_sub == "google-sub-1"
    assert user.password_hash is None
    assert user.email_verified_at is not None
    assert user.name == "New User"
    # Sign-in must not connect Gmail.
    assert user.gmail_oauth_refresh_token is None

    # The refresh cookie restores a normal session, same as password login.
    refreshed = client.post("/api/auth/refresh")
    assert refreshed.status_code == 200
    assert refreshed.json()["user"]["email"] == "new.user@gmail.com"
    assert refreshed.json()["user"]["has_password"] is False
    assert refreshed.json()["user"]["has_google_signin"] is True

    # Code exchange used the sign-in callback, not the Gmail one.
    token_call = google_http["calls"]["post"][0]
    assert token_call["data"]["redirect_uri"].endswith("/api/auth/google/callback")


def test_existing_password_account_linked_by_verified_email(
    client, db, google_configured, google_http
):
    register_user(client, email="new.user@gmail.com", password="correct horse battery")
    user = db.query(User).filter(User.email == "new.user@gmail.com").one()
    assert user.google_sub is None
    assert user.email_verified_at is None

    _, params = _start(client)
    response = _callback(client, params["state"][0])
    assert response.status_code == 303
    assert response.headers["location"] == "http://localhost:3000/dashboard"

    db.refresh(user)
    assert user.google_sub == "google-sub-1"
    assert user.google_linked_at is not None
    assert user.email_verified_at is not None  # Google verified it
    assert user.password_hash  # password login keeps working
    assert db.query(User).count() == 1  # linked, not duplicated

    login = client.post(
        "/api/auth/login",
        json={"email": "new.user@gmail.com", "password": "correct horse battery"},
    )
    assert login.status_code == 200


def test_returning_google_user_signs_in_by_sub(
    client, db, google_configured, google_http
):
    _, params = _start(client, return_to="signup")
    _callback(client, params["state"][0])

    # Same sub, changed Google email/name: still the same account.
    google_http["handlers"]["userinfo"] = lambda headers: FakeResponse(200, {
        "sub": "google-sub-1",
        "email": "renamed@gmail.com",
        "email_verified": True,
        "name": "Renamed",
    })
    _, params = _start(client, next="/campaigns")
    response = _callback(client, params["state"][0])
    assert response.status_code == 303
    assert response.headers["location"] == "http://localhost:3000/campaigns"
    assert db.query(User).count() == 1


def test_unverified_google_email_rejected(client, db, google_configured, google_http):
    google_http["handlers"]["userinfo"] = lambda headers: FakeResponse(200, {
        "sub": "google-sub-2",
        "email": "victim@example.com",
        "email_verified": False,
        "name": "Attacker",
    })
    _, params = _start(client)
    response = _callback(client, params["state"][0])
    assert response.status_code == 303
    assert response.headers["location"] == (
        "http://localhost:3000/login?google=error&reason=email_unverified"
    )
    assert "rf_refresh=" not in response.headers.get("set-cookie", "")
    assert db.query(User).count() == 0


def test_missing_email_rejected(client, db, google_configured, google_http):
    google_http["handlers"]["userinfo"] = lambda headers: FakeResponse(200, {
        "sub": "google-sub-3",
        "email_verified": True,
    })
    _, params = _start(client, return_to="signup")
    response = _callback(client, params["state"][0])
    assert response.headers["location"] == (
        "http://localhost:3000/signup?google=error&reason=userinfo_failed"
    )
    assert db.query(User).count() == 0


def test_conflicting_google_link_rejected(client, db, google_configured, google_http):
    register_user(client, email="new.user@gmail.com")
    user = db.query(User).filter(User.email == "new.user@gmail.com").one()
    user.google_sub = "someone-elses-sub"
    db.commit()

    _, params = _start(client)
    response = _callback(client, params["state"][0])
    assert response.headers["location"].endswith("reason=account_conflict")
    db.refresh(user)
    assert user.google_sub == "someone-elses-sub"


def test_tampered_state_rejected(client, db, google_configured, google_http):
    _, params = _start(client)
    state = params["state"][0]
    tampered = state[:-2] + ("aa" if not state.endswith("aa") else "bb")
    response = _callback(client, tampered)
    assert response.headers["location"].endswith("reason=state_invalid")
    assert db.query(User).count() == 0
    assert google_http["calls"]["post"] == []  # code never exchanged


def test_gmail_state_cannot_be_used_for_signin(client, db, google_configured, google_http):
    register_user(client, email="owner@example.com")
    user = db.query(User).filter(User.email == "owner@example.com").one()
    gmail_url = gmail_oauth.build_authorization_url(user, "settings")
    gmail_state = parse_qs(urlparse(gmail_url).query)["state"][0]

    response = _callback(client, gmail_state)
    assert response.headers["location"].endswith("reason=state_invalid")
    assert google_http["calls"]["post"] == []


def test_signin_state_cannot_be_used_for_gmail_connect(
    client, db, google_configured, google_http
):
    _, params = _start(client)
    response = client.get(
        "/api/integrations/gmail/callback",
        params={"code": "auth-code", "state": params["state"][0]},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert "gmail=error" in response.headers["location"]
    assert "reason=state_invalid" in response.headers["location"]
    assert google_http["calls"]["post"] == []


def test_access_denied_redirects_with_reason(client, google_configured):
    _, params = _start(client, return_to="signup")
    response = client.get(
        "/api/auth/google/callback",
        params={"error": "access_denied", "state": params["state"][0]},
        follow_redirects=False,
    )
    assert response.headers["location"] == (
        "http://localhost:3000/signup?google=error&reason=access_denied"
    )


def test_open_redirect_next_is_ignored(client, db, google_configured, google_http):
    _, params = _start(client, return_to="signup")
    _callback(client, params["state"][0])  # create the account first
    _, params = _start(client, next="//evil.example.com/phish")
    response = _callback(client, params["state"][0])
    assert response.headers["location"] == "http://localhost:3000/dashboard"


def test_google_only_user_can_set_password_and_delete(
    client, db, google_configured, google_http
):
    _, params = _start(client, return_to="signup")
    _callback(client, params["state"][0])
    refreshed = client.post("/api/auth/refresh")
    headers = {"Authorization": f"Bearer {refreshed.json()['access_token']}"}

    # Password login fails (none set) with the generic message.
    login = client.post(
        "/api/auth/login",
        json={"email": "new.user@gmail.com", "password": "whatever123"},
    )
    assert login.status_code == 401

    # Setting a first password needs no current password.
    changed = client.post(
        "/api/auth/change-password",
        json={"new_password": "a-strong-password-1"},
        headers=headers,
    )
    assert changed.status_code == 200, changed.text
    login = client.post(
        "/api/auth/login",
        json={"email": "new.user@gmail.com", "password": "a-strong-password-1"},
    )
    assert login.status_code == 200


def test_google_only_delete_requires_email_confirmation(
    client, db, google_configured, google_http
):
    _, params = _start(client, return_to="signup")
    _callback(client, params["state"][0])
    refreshed = client.post("/api/auth/refresh")
    headers = {"Authorization": f"Bearer {refreshed.json()['access_token']}"}

    wrong = client.request(
        "DELETE", "/api/auth/account", json={"confirm_email": "nope@gmail.com"},
        headers=headers,
    )
    assert wrong.status_code == 401
    assert db.query(User).count() == 1

    deleted = client.request(
        "DELETE", "/api/auth/account",
        json={"confirm_email": "new.user@gmail.com"}, headers=headers,
    )
    assert deleted.status_code == 200, deleted.text
    assert db.query(User).count() == 0


def test_resolve_user_race_falls_back_to_existing(db, google_configured):
    existing = User(email="race@gmail.com", name="Racer", google_sub="sub-race")
    db.add(existing)
    db.commit()
    user, created = google_signin.resolve_user(db, {
        "sub": "sub-race",
        "email": "race@gmail.com",
        "email_verified": "true",  # Google sometimes sends a string
        "name": "Racer",
    })
    assert user.id == existing.id
    assert created is False
