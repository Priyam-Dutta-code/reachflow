"""Connect Gmail — Google OAuth 2.0 authorization-code flow, send-only.

Scope discipline: ``openid email gmail.send`` and nothing else. Reading the
inbox (reply detection) would need restricted scopes + a CASA security
assessment, so it stays on the legacy app-password/IMAP path for now and is
honestly reported as unavailable for OAuth-only users. See
docs/GMAIL_OAUTH.md for the operator runbook and verification path.

Security notes:
- Confidential client (client secret stays server-side) + PKCE S256. The
  code verifier travels inside the signed state JWT *encrypted* with the
  app secret manager, so the state alone cannot redeem an intercepted code.
- State is a short-lived signed JWT bound to the ReachFlow user id.
- Refresh/access tokens are stored Fernet-encrypted (enc: prefix) via the
  existing secret manager and are never logged or returned by the API.
- Disabled-safe: without GOOGLE_CLIENT_ID/SECRET every entry point reports
  "not configured" instead of failing obscurely.
"""
import base64
import hashlib
import logging
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from urllib.parse import urlencode

import httpx
import jwt
from sqlalchemy.orm import Session

from app.core.security import get_secret_manager
from app.core.settings import get_settings
from app.db.models import User

logger = logging.getLogger("reachflow.gmail_oauth")

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
REVOKE_URL = "https://oauth2.googleapis.com/revoke"
SEND_URL = "https://gmail.googleapis.com/gmail/v1/users/me/messages/send"

GMAIL_SEND_SCOPE = "https://www.googleapis.com/auth/gmail.send"
SCOPES = ["openid", "email", GMAIL_SEND_SCOPE]
STATE_TTL_MINUTES = 10
RETURN_TARGETS = {"settings", "onboarding"}
AMBIGUOUS_PREFIX = "send_timeout_ambiguous"


class GmailOAuthError(Exception):
    """OAuth failure with a machine-readable ``code`` for UI mapping."""

    def __init__(self, code: str, message: str = ""):
        super().__init__(message or code)
        self.code = code


def is_configured() -> bool:
    return get_settings().gmail_oauth_configured


def is_connected(user: User) -> bool:
    return bool(user.gmail_oauth_refresh_token)


def status_dict(user: User) -> dict:
    scopes = (user.gmail_oauth_scopes or "").split()
    return {
        "configured": is_configured(),
        "connected": is_connected(user),
        "email": user.gmail_oauth_email,
        "scopes": scopes,
        "send_only": GMAIL_SEND_SCOPE in scopes and not any(
            "readonly" in s or "modify" in s or s.endswith("mail.google.com/") for s in scopes
        ),
        "connected_at": str(user.gmail_oauth_connected_at) if user.gmail_oauth_connected_at else None,
        # Reply detection needs inbox read access, which send-only OAuth
        # deliberately does not request. It remains available only via the
        # legacy app-password fallback.
        "reply_detection_available": bool(user.gmail_password),
        "reply_detection_note": (
            None
            if user.gmail_password
            else "Reply detection needs inbox access, which Connect Gmail "
            "(send-only) does not request. It is available only with the "
            "advanced app-password fallback."
        ),
    }


# ── Authorization URL + state ─────────────────────────────────────────

def _state_secret() -> str:
    settings = get_settings()
    secret = settings.jwt_secret or settings.app_encryption_key
    if not secret:
        raise GmailOAuthError("gmail_oauth_not_configured", "Server secrets are not configured.")
    return secret


def build_authorization_url(user: User, return_to: str = "settings") -> str:
    """Google consent URL for this user. Raises GmailOAuthError if disabled."""
    settings = get_settings()
    if not settings.gmail_oauth_configured:
        raise GmailOAuthError(
            "gmail_oauth_not_configured",
            "Connect Gmail is not configured on this server yet.",
        )
    target = return_to if return_to in RETURN_TARGETS else "settings"
    verifier = secrets.token_urlsafe(64)
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
        .rstrip(b"=")
        .decode()
    )
    now = datetime.now(timezone.utc)
    state = jwt.encode(
        {
            "sub": user.id,
            "purpose": "gmail_oauth",
            "nonce": uuid.uuid4().hex,
            "return_to": target,
            # Encrypted: state is signed, not secret — anyone holding the
            # callback URL could otherwise read the PKCE verifier.
            "pkce": get_secret_manager().encrypt(verifier),
            "iat": now,
            "exp": now + timedelta(minutes=STATE_TTL_MINUTES),
        },
        _state_secret(),
        algorithm="HS256",
    )
    params = {
        "client_id": settings.google_client_id,
        "redirect_uri": settings.gmail_oauth_redirect_uri,
        "response_type": "code",
        "scope": " ".join(SCOPES),
        "access_type": "offline",  # refresh token for background sending
        "prompt": "consent",  # always re-issue a refresh token on reconnect
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "include_granted_scopes": "false",
    }
    return f"{AUTH_URL}?{urlencode(params)}"


def parse_state(state: str) -> dict:
    """Validate the callback state; returns {user_id, return_to, verifier}."""
    try:
        payload = jwt.decode(state or "", _state_secret(), algorithms=["HS256"])
    except jwt.ExpiredSignatureError as exc:
        raise GmailOAuthError("state_expired", "This connect link expired. Please try again.") from exc
    except jwt.InvalidTokenError as exc:
        raise GmailOAuthError("state_invalid", "This connect link is invalid. Please try again.") from exc
    if payload.get("purpose") != "gmail_oauth" or not payload.get("sub"):
        raise GmailOAuthError("state_invalid", "This connect link is invalid. Please try again.")
    try:
        verifier = get_secret_manager().decrypt(payload.get("pkce") or "")
    except RuntimeError as exc:
        raise GmailOAuthError("state_invalid", "This connect link is invalid. Please try again.") from exc
    return {
        "user_id": payload["sub"],
        "return_to": payload.get("return_to") if payload.get("return_to") in RETURN_TARGETS else "settings",
        "verifier": verifier,
    }


# ── Google HTTP calls (mocked in tests) ───────────────────────────────

def _google_error(response: httpx.Response) -> tuple[str, str]:
    """(code, message) from a Google error body — never includes tokens."""
    try:
        body = response.json()
    except Exception:
        return "", ""
    if isinstance(body, dict):
        err = body.get("error")
        if isinstance(err, dict):  # Gmail API shape
            return str(err.get("status") or ""), str(err.get("message") or "")[:200]
        return str(err or ""), str(body.get("error_description") or "")[:200]
    return "", ""


def exchange_code(code: str, verifier: str, redirect_uri: str | None = None) -> dict:
    """Redeem an authorization code. ``redirect_uri`` defaults to the
    Connect Gmail callback; Google sign-in passes its own callback (Google
    requires it to match the one used in the authorization request)."""
    settings = get_settings()
    try:
        response = httpx.post(
            TOKEN_URL,
            data={
                "code": code,
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "redirect_uri": redirect_uri or settings.gmail_oauth_redirect_uri,
                "grant_type": "authorization_code",
                "code_verifier": verifier,
            },
            timeout=15,
        )
    except httpx.HTTPError as exc:
        raise GmailOAuthError("google_unreachable", "Could not reach Google. Please try again.") from exc
    if response.status_code != 200:
        code_name, _ = _google_error(response)
        logger.warning("gmail oauth code exchange failed: %s", code_name or response.status_code)
        raise GmailOAuthError("code_exchange_failed", "Google rejected the sign-in. Please try again.")
    return response.json()


def fetch_userinfo(access_token: str) -> dict:
    try:
        response = httpx.get(
            USERINFO_URL,
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=15,
        )
    except httpx.HTTPError as exc:
        raise GmailOAuthError("google_unreachable", "Could not reach Google. Please try again.") from exc
    if response.status_code != 200:
        raise GmailOAuthError("userinfo_failed", "Could not confirm your Google account. Please try again.")
    return response.json()


def store_connection(db: Session, user: User, token_payload: dict, userinfo: dict) -> None:
    """Persist a fresh consent. Raises GmailOAuthError on unusable grants."""
    granted = (token_payload.get("scope") or "").split()
    if GMAIL_SEND_SCOPE not in granted:
        raise GmailOAuthError(
            "scope_not_granted",
            "Gmail sending permission was not granted, so nothing was connected.",
        )
    email = (userinfo.get("email") or "").strip().lower()
    if not email:
        raise GmailOAuthError("userinfo_failed", "Google did not return an email address.")

    sm = get_secret_manager()
    refresh_token = token_payload.get("refresh_token") or ""
    if not refresh_token:
        # prompt=consent should always yield one; if Google omits it on a
        # same-account reconnect, keep the token we already hold.
        if is_connected(user) and (user.gmail_oauth_email or "").lower() == email:
            refresh_token = sm.decrypt(user.gmail_oauth_refresh_token)
        else:
            raise GmailOAuthError(
                "no_refresh_token",
                "Google did not issue offline access. Please reconnect and approve access.",
            )

    user.gmail_oauth_email = email
    user.gmail_oauth_refresh_token = sm.encrypt(refresh_token)
    access_token = token_payload.get("access_token") or ""
    user.gmail_oauth_access_token = sm.encrypt(access_token) if access_token else None
    expires_in = int(token_payload.get("expires_in") or 3600)
    user.gmail_oauth_access_token_expires_at = (
        datetime.utcnow() + timedelta(seconds=expires_in) if access_token else None
    )
    user.gmail_oauth_scopes = " ".join(granted)
    user.gmail_oauth_connected_at = datetime.utcnow()
    # Campaigns send as the connected account; keep identity/footer aligned.
    user.sender_email = email
    db.commit()
    logger.info("gmail oauth connected", extra={"event": "gmail_oauth_connected"})


def clear_connection(user: User, *, keep_email: bool = False) -> None:
    user.gmail_oauth_refresh_token = None
    user.gmail_oauth_access_token = None
    user.gmail_oauth_access_token_expires_at = None
    user.gmail_oauth_scopes = None
    if not keep_email:
        user.gmail_oauth_email = None
        user.gmail_oauth_connected_at = None


def disconnect(db: Session, user: User) -> dict:
    """Revoke at Google (best effort) and clear stored tokens regardless."""
    sm = get_secret_manager()
    token = ""
    for stored in (user.gmail_oauth_refresh_token, user.gmail_oauth_access_token):
        if stored:
            try:
                token = sm.decrypt(stored)
                break
            except RuntimeError:
                continue
    revoked = False
    if token:
        try:
            response = httpx.post(REVOKE_URL, data={"token": token}, timeout=10)
            revoked = response.status_code == 200
        except httpx.HTTPError:
            revoked = False
    clear_connection(user)
    db.commit()
    logger.info("gmail oauth disconnected (revoked=%s)", revoked, extra={"event": "gmail_oauth_disconnected"})
    return {"revoked_at_google": revoked, **status_dict(user)}


# ── Access tokens ─────────────────────────────────────────────────────

def _cached_access_token(user: User) -> str:
    if not user.gmail_oauth_access_token or not user.gmail_oauth_access_token_expires_at:
        return ""
    if user.gmail_oauth_access_token_expires_at <= datetime.utcnow() + timedelta(seconds=60):
        return ""
    try:
        return get_secret_manager().decrypt(user.gmail_oauth_access_token)
    except RuntimeError:
        return ""


def refresh_access_token(db: Session | None, user: User) -> str:
    """Mint a fresh access token from the stored refresh token."""
    settings = get_settings()
    if not settings.gmail_oauth_configured:
        raise GmailOAuthError("gmail_oauth_not_configured", "Connect Gmail is not configured.")
    if not is_connected(user):
        raise GmailOAuthError("gmail_reconnect_required", "Gmail is not connected.")
    try:
        refresh_token = get_secret_manager().decrypt(user.gmail_oauth_refresh_token)
    except RuntimeError as exc:
        raise GmailOAuthError("gmail_reconnect_required", "Stored Gmail access is unreadable.") from exc

    try:
        response = httpx.post(
            TOKEN_URL,
            data={
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token",
            },
            timeout=15,
        )
    except httpx.HTTPError as exc:
        raise GmailOAuthError("google_unreachable", "Could not reach Google.") from exc

    if response.status_code != 200:
        code_name, _ = _google_error(response)
        if code_name == "invalid_grant":
            # Revoked, expired (Testing-mode tokens die after 7 days), or the
            # user changed their Google password. Force a clean reconnect.
            clear_connection(user, keep_email=True)
            if db is not None:
                db.commit()
            raise GmailOAuthError(
                "gmail_reconnect_required",
                "Gmail access expired or was revoked. Please reconnect Gmail.",
            )
        raise GmailOAuthError("token_refresh_failed", "Could not refresh Gmail access.")

    payload = response.json()
    access_token = payload.get("access_token") or ""
    if not access_token:
        raise GmailOAuthError("token_refresh_failed", "Google returned no access token.")
    sm = get_secret_manager()
    user.gmail_oauth_access_token = sm.encrypt(access_token)
    user.gmail_oauth_access_token_expires_at = datetime.utcnow() + timedelta(
        seconds=int(payload.get("expires_in") or 3600)
    )
    if payload.get("refresh_token"):  # Google occasionally rotates it
        user.gmail_oauth_refresh_token = sm.encrypt(payload["refresh_token"])
    if db is not None:
        db.commit()
    return access_token


def get_access_token(db: Session | None, user: User, *, force_refresh: bool = False) -> str:
    if not force_refresh:
        cached = _cached_access_token(user)
        if cached:
            return cached
    return refresh_access_token(db, user)


# ── Sending ───────────────────────────────────────────────────────────

def build_raw_message(
    from_email: str, to_email: str, subject: str, body: str, list_unsubscribe: str | None = None
) -> str:
    """RFC 822 message identical in headers to the legacy SMTP path."""
    msg = MIMEMultipart()
    msg["From"] = from_email
    msg["To"] = to_email
    msg["Subject"] = subject
    if list_unsubscribe:
        msg["List-Unsubscribe"] = f"<{list_unsubscribe}>"
        msg["List-Unsubscribe-Post"] = "List-Unsubscribe=One-Click"
    msg.attach(MIMEText(body, "plain"))
    return msg.as_string()


def _send_once(access_token: str, raw_message: str) -> httpx.Response:
    encoded = base64.urlsafe_b64encode(raw_message.encode("utf-8")).decode()
    return httpx.post(
        SEND_URL,
        json={"raw": encoded},
        headers={"Authorization": f"Bearer {access_token}"},
        timeout=20,
    )


def send_via_gmail_api(
    db: Session | None,
    user: User,
    to_email: str,
    subject: str,
    body: str,
    list_unsubscribe: str | None = None,
) -> tuple[bool, str | None]:
    """Send through the Gmail API. Same (ok, error) contract as send_smtp.

    Ambiguity rule: a timeout/network failure *after* the request was
    dispatched, or a 5xx, may mean Google accepted the message. Those
    errors carry the ``send_timeout_ambiguous`` prefix so the send engine
    keeps the lead claimed instead of retrying into a duplicate.
    """
    from_email = user.gmail_oauth_email or user.sender_email or user.email
    raw = build_raw_message(from_email, to_email, subject, body, list_unsubscribe)
    try:
        access_token = get_access_token(db, user)
        try:
            response = _send_once(access_token, raw)
        except (httpx.ConnectError, httpx.ConnectTimeout):
            return False, "gmail_api_unreachable: could not connect to Google"
        except httpx.HTTPError:
            return False, f"{AMBIGUOUS_PREFIX}: Gmail send timed out; delivery unknown"

        if response.status_code == 401:
            # Stale/revoked access token: the first attempt was rejected
            # before sending, so one retry with a fresh token is safe.
            access_token = get_access_token(db, user, force_refresh=True)
            try:
                response = _send_once(access_token, raw)
            except (httpx.ConnectError, httpx.ConnectTimeout):
                return False, "gmail_api_unreachable: could not connect to Google"
            except httpx.HTTPError:
                return False, f"{AMBIGUOUS_PREFIX}: Gmail send timed out; delivery unknown"
    except GmailOAuthError as exc:
        return False, f"{exc.code}: {exc}"

    if response.status_code == 200:
        return True, None

    _, message = _google_error(response)
    status = response.status_code
    if status == 401:
        return False, "gmail_reconnect_required: Gmail access was rejected. Please reconnect Gmail."
    if status == 403 and "insufficient" in message.lower():
        return False, "gmail_reconnect_required: Gmail sending permission is missing. Please reconnect Gmail."
    if status == 429:
        return False, f"gmail_api_rate_limited: {message or 'Gmail quota exceeded'}"
    if status >= 500:
        return False, f"{AMBIGUOUS_PREFIX}: Gmail API error {status}; delivery unknown"
    return False, f"gmail_api_{status}: {message or 'send rejected'}"
