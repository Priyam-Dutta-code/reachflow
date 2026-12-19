"""Integrations — Connect Gmail (Google OAuth, send-only).

Flow: authenticated POST /gmail/connect returns a Google consent URL; the
browser goes to Google and returns to GET /gmail/callback (public, but the
signed state binds it to the user who started it); the callback exchanges
the code server-side and redirects back into the web app with a
``?gmail=connected|error`` flag the UI turns into a friendly message.
"""
import logging

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.rate_limit import enforce_rate_limit
from app.core.settings import get_settings
from app.db.models import User
from app.db.session import get_db
from app.services import gmail_oauth

router = APIRouter()
logger = logging.getLogger("reachflow.integrations")


class GmailConnectRequest(BaseModel):
    return_to: str = Field(default="settings", max_length=20)


@router.get("/gmail/status")
def gmail_status(current_user: User = Depends(get_current_user)):
    return gmail_oauth.status_dict(current_user)


@router.post("/gmail/connect")
def gmail_connect(
    body: GmailConnectRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
):
    enforce_rate_limit(request, "gmail_connect", limit=10, window_seconds=300, identifier=current_user.id)
    try:
        url = gmail_oauth.build_authorization_url(current_user, body.return_to)
    except gmail_oauth.GmailOAuthError as exc:
        raise HTTPException(
            503,
            {
                "message": "Connect Gmail isn't configured on this server yet. "
                "You can still use the advanced app-password fallback in Settings.",
                "reason": exc.code,
            },
        ) from exc
    return {"authorization_url": url}


def _landing(return_to: str, outcome: str, reason: str | None = None) -> RedirectResponse:
    app_url = get_settings().app_url.rstrip("/")
    if return_to == "onboarding":
        url = f"{app_url}/onboarding?step=2&gmail={outcome}"
    else:
        url = f"{app_url}/settings?gmail={outcome}"
    if reason:
        url += f"&reason={reason}"
    return RedirectResponse(url, status_code=303)


@router.get("/gmail/callback")
def gmail_callback(
    request: Request,
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    # Rate-limit by IP: this endpoint is public (state is the credential).
    enforce_rate_limit(request, "gmail_callback", limit=20, window_seconds=300)
    try:
        parsed = gmail_oauth.parse_state(state or "")
    except gmail_oauth.GmailOAuthError as exc:
        return _landing("settings", "error", exc.code)

    return_to = parsed["return_to"]
    if error or not code:
        reason = "access_denied" if error == "access_denied" else "missing_code"
        return _landing(return_to, "error", reason)

    user = db.get(User, parsed["user_id"])
    if not user:
        return _landing(return_to, "error", "account_not_found")

    try:
        tokens = gmail_oauth.exchange_code(code, parsed["verifier"])
        userinfo = gmail_oauth.fetch_userinfo(tokens.get("access_token") or "")
        gmail_oauth.store_connection(db, user, tokens, userinfo)
    except gmail_oauth.GmailOAuthError as exc:
        db.rollback()
        logger.warning("gmail oauth callback failed: %s", exc.code)
        return _landing(return_to, "error", exc.code)

    return _landing(return_to, "connected")


@router.post("/gmail/disconnect")
def gmail_disconnect(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    enforce_rate_limit(request, "gmail_disconnect", limit=10, window_seconds=300, identifier=current_user.id)
    return gmail_oauth.disconnect(db, current_user)
