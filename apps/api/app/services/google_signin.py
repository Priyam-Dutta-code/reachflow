"""Continue with Google — sign-in/sign-up via Google OAuth (identity only).

This is a *separate* flow from Connect Gmail (``gmail_oauth.py``) even
though both use the same Google OAuth client credentials:

- Scopes here are ``openid email profile`` only — no ``gmail.send``, no
  offline access, no refresh token stored. Signing in never grants
  ReachFlow permission to send mail; that stays an explicit Connect Gmail
  step in Settings/onboarding.
- The state JWT carries ``purpose="google_signin"`` (Connect Gmail uses
  ``purpose="gmail_oauth"``) and the callback path is different, so the
  two flows cannot be confused or replayed into each other.
- PKCE S256 with the verifier encrypted inside the signed state, exactly
  like Connect Gmail.

Account resolution (see ``resolve_user``):
- Known ``google_sub`` → that account.
- Else a verified Google email matching an existing account → link the
  Google identity to it (password login keeps working).
- Else create a passwordless account with the email already verified
  (Google verified it). The user can set a password later in Settings.

Unverified or missing Google emails are rejected: linking on an
unverified email would let anyone who can register that address at
Google take over the matching ReachFlow account.
"""
import base64
import hashlib
import logging
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import jwt
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import get_secret_manager
from app.core.settings import get_settings
from app.db.models import User
from app.services import gmail_oauth
from app.services.gmail_oauth import GmailOAuthError
from app.services.verticals import default_plan_key, get_plan, normalize_vertical

logger = logging.getLogger("reachflow.google_signin")

SCOPES = ["openid", "email", "profile"]
STATE_TTL_MINUTES = 10
RETURN_TARGETS = {"login", "signup"}


class GoogleSignInError(GmailOAuthError):
    """Sign-in failure with a machine-readable ``code`` for UI mapping."""


def is_configured() -> bool:
    return get_settings().google_signin_configured


def _safe_next(value: str | None) -> str:
    """Internal paths only — never an open redirect."""
    candidate = (value or "").strip()
    if candidate.startswith("/") and not candidate.startswith("//") and "\\" not in candidate:
        return candidate
    return ""


def build_authorization_url(
    return_to: str = "login", next_path: str = "", vertical: str = ""
) -> str:
    """Google consent URL for sign-in. Raises GoogleSignInError if disabled."""
    settings = get_settings()
    if not settings.google_signin_configured:
        raise GoogleSignInError(
            "google_signin_not_configured",
            "Google sign-in is not configured on this server yet.",
        )
    target = return_to if return_to in RETURN_TARGETS else "login"
    verifier = secrets.token_urlsafe(64)
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
        .rstrip(b"=")
        .decode()
    )
    now = datetime.now(timezone.utc)
    state = jwt.encode(
        {
            "purpose": "google_signin",
            "nonce": uuid.uuid4().hex,
            "return_to": target,
            "next": _safe_next(next_path),
            "vertical": normalize_vertical(vertical) if vertical else "",
            # Encrypted: state is signed, not secret — anyone holding the
            # callback URL could otherwise read the PKCE verifier.
            "pkce": get_secret_manager().encrypt(verifier),
            "iat": now,
            "exp": now + timedelta(minutes=STATE_TTL_MINUTES),
        },
        gmail_oauth._state_secret(),
        algorithm="HS256",
    )
    params = {
        "client_id": settings.google_client_id,
        "redirect_uri": settings.google_signin_redirect_uri,
        "response_type": "code",
        "scope": " ".join(SCOPES),
        # Identity only: no offline access, nothing stored from Google
        # beyond the account id (sub), email, and display name.
        "access_type": "online",
        "prompt": "select_account",
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "include_granted_scopes": "false",
    }
    return f"{gmail_oauth.AUTH_URL}?{urlencode(params)}"


def parse_state(state: str) -> dict:
    """Validate the callback state; returns flow context + PKCE verifier."""
    try:
        payload = jwt.decode(state or "", gmail_oauth._state_secret(), algorithms=["HS256"])
    except jwt.ExpiredSignatureError as exc:
        raise GoogleSignInError(
            "state_expired", "This sign-in link expired. Please try again."
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise GoogleSignInError(
            "state_invalid", "This sign-in link is invalid. Please try again."
        ) from exc
    if payload.get("purpose") != "google_signin":
        raise GoogleSignInError(
            "state_invalid", "This sign-in link is invalid. Please try again."
        )
    try:
        verifier = get_secret_manager().decrypt(payload.get("pkce") or "")
    except RuntimeError as exc:
        raise GoogleSignInError(
            "state_invalid", "This sign-in link is invalid. Please try again."
        ) from exc
    return {
        "return_to": payload.get("return_to")
        if payload.get("return_to") in RETURN_TARGETS
        else "login",
        "next": _safe_next(payload.get("next")),
        "vertical": normalize_vertical(payload.get("vertical"))
        if payload.get("vertical")
        else "",
        "verifier": verifier,
    }


def exchange_code(code: str, verifier: str) -> dict:
    """Redeem the code at Google (mocked at the httpx layer in tests)."""
    return gmail_oauth.exchange_code(
        code, verifier, redirect_uri=get_settings().google_signin_redirect_uri
    )


def _email_verified(userinfo: dict) -> bool:
    value = userinfo.get("email_verified")
    return value is True or (isinstance(value, str) and value.lower() == "true")


def resolve_user(db: Session, userinfo: dict, vertical: str = "") -> tuple[User, bool]:
    """Map a Google identity to a ReachFlow account.

    Returns ``(user, created)``. Raises GoogleSignInError for identities
    that must not be signed in (missing/unverified email, conflicting
    link).
    """
    sub = str(userinfo.get("sub") or "").strip()
    email = (userinfo.get("email") or "").strip().lower()
    name = (userinfo.get("name") or "").strip()[:80]
    if not sub or not email:
        raise GoogleSignInError(
            "userinfo_failed", "Google did not return an email address."
        )
    if not _email_verified(userinfo):
        raise GoogleSignInError(
            "email_unverified",
            "Your Google email isn't verified, so we can't sign you in with it. "
            "Verify it with Google or use email and password.",
        )

    user = db.query(User).filter(User.google_sub == sub).first()
    if user:
        if name and not user.name:
            user.name = name
            db.commit()
        return user, False

    user = db.query(User).filter(User.email == email).first()
    if user:
        if user.google_sub and user.google_sub != sub:
            # This email is already linked to a different Google account.
            raise GoogleSignInError(
                "account_conflict",
                "This email is already linked to a different Google account. "
                "Log in with your password instead.",
            )
        user.google_sub = sub
        user.google_linked_at = datetime.utcnow()
        if not user.email_verified_at:
            user.email_verified_at = datetime.utcnow()
        if name and not user.name:
            user.name = name
        db.commit()
        logger.info("google identity linked", extra={"event": "google_signin_linked"})
        return user, False

    vertical = normalize_vertical(vertical) if vertical else normalize_vertical(None)
    plan = get_plan(default_plan_key(vertical), vertical)
    user = User(
        email=email,
        name=name or None,
        password_hash=None,  # passwordless; can set one later in Settings
        google_sub=sub,
        google_linked_at=datetime.utcnow(),
        email_verified_at=datetime.utcnow(),
        vertical=vertical,
        plan=plan["plan_type"],
        plan_key=plan["id"],
        credits=plan["credits"],
        leads_quota=plan["leads_quota"],
        leads_used=0,
        emails_sent=0,
        billing_period_start=datetime.utcnow(),
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        # Concurrent first sign-in / registration won the race; sign in as
        # whichever row now exists for this identity instead of failing.
        db.rollback()
        existing = (
            db.query(User).filter(User.google_sub == sub).first()
            or db.query(User).filter(User.email == email).first()
        )
        if existing is None:
            raise
        if existing.google_sub and existing.google_sub != sub:
            raise GoogleSignInError(
                "account_conflict",
                "This email is already linked to a different Google account. "
                "Log in with your password instead.",
            ) from None
        if not existing.google_sub:
            existing.google_sub = sub
            existing.google_linked_at = datetime.utcnow()
            db.commit()
        return existing, False
    db.refresh(user)
    logger.info("user registered via google", extra={"event": "google_signin_register"})
    return user, True
