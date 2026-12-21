"""User profile helpers — PORTED from V1 `routers/auth.py` (contract-bearing).

`user_dict` is the `/api/auth/me` response shape (Part IV contract), extended
with `email_verified`. The vertical→plan remap rules and `missing_setup[]`
logic are V1 behavior, unchanged.
"""
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.core.security import get_secret_manager
from app.db.models import PlanType, User
from app.services.verticals import (
    entitlements_for_user,
    equivalent_plan,
    get_plan,
    get_vertical_config,
    matching_plan_key,
    normalize_vertical,
    plan_for_user,
)


def migrate_sensitive_fields(user: User, db: Session) -> None:
    """Encrypt any plaintext secrets (V1-imported rows)."""
    sm = get_secret_manager()
    changed = False
    if sm.needs_migration(user.gmail_password):
        user.gmail_password = sm.encrypt(user.gmail_password)
        changed = True
    if sm.needs_migration(user.groq_api_key):
        user.groq_api_key = sm.encrypt(user.groq_api_key)
        changed = True
    for field in ("gmail_oauth_refresh_token", "gmail_oauth_access_token"):
        if sm.needs_migration(getattr(user, field, None)):
            setattr(user, field, sm.encrypt(getattr(user, field)))
            changed = True
    if changed:
        db.commit()
        db.refresh(user)


ALLOWANCE_WINDOW = timedelta(days=30)


def ensure_product_profile(user: User, db: Session) -> None:
    """Normalize vertical/plan and enforce the billing lifecycle.

    Runs on every authenticated request, so it must be cheap and must NOT
    refill allowances: credits/quota reset only when the 30-day allowance
    window rolls over, and a paid plan downgrades to free once
    ``subscription_end`` passes. (Previously free credits were topped back
    up on every request, so they never actually ran out.)
    """
    changed = False
    now = datetime.utcnow()

    normalized_vertical = normalize_vertical(user.vertical)
    if user.vertical != normalized_vertical:
        user.vertical = normalized_vertical
        changed = True

    current_plan = plan_for_user(user)
    if current_plan.get("vertical") != normalized_vertical:
        # plan_key belongs to another vertical (legacy rows) — remap to a
        # plan worth no more than the current one (never a free upgrade)
        remapped = equivalent_plan(normalized_vertical, current_plan)
        user.plan_key = remapped["id"]
        current_plan = remapped
        changed = True
    elif not (user.plan_key or "").strip():
        user.plan_key = current_plan["id"]
        changed = True

    if user.plan != current_plan["plan_type"]:
        user.plan = current_plan["plan_type"]
        changed = True

    # Paid plan expired -> downgrade to the free plan of the same vertical.
    # Credits already granted/purchased are kept; entitlements and the lead
    # quota drop to free levels and usage resets for the new window.
    if (
        user.plan != PlanType.free
        and user.subscription_end is not None
        and user.subscription_end <= now
    ):
        free_plan = get_plan(matching_plan_key(normalized_vertical, PlanType.free))
        user.plan = PlanType.free
        user.plan_key = free_plan["id"]
        user.leads_quota = free_plan["leads_quota"]
        user.leads_used = 0
        user.subscription_end = None
        user.billing_period_start = now
        current_plan = free_plan
        changed = True

    if user.plan == PlanType.free and (user.leads_quota or 0) != current_plan["leads_quota"]:
        user.leads_quota = current_plan["leads_quota"]
        changed = True

    # Monthly allowance rollover (free plans; paid usage resets on purchase).
    if user.billing_period_start is None:
        user.billing_period_start = user.created_at or now
        changed = True
    if user.plan == PlanType.free and now >= user.billing_period_start + ALLOWANCE_WINDOW:
        user.leads_used = 0
        user.credits = max(user.credits or 0, current_plan["credits"])
        user.billing_period_start = now
        changed = True

    if changed:
        db.commit()
        db.refresh(user)


def update_sensitive_fields(
    user: User, fields: dict, *, allow_secret_clear: bool = False
) -> None:
    """Apply profile updates; encrypts secrets, remaps plan on vertical change."""
    sm = get_secret_manager()
    # OAuth connection fields are owned by the integrations flow; a profile
    # payload must never set or clear them (or identity/billing fields).
    protected = {
        "id", "email", "password_hash", "email_verified_at", "plan", "plan_key",
        "credits", "leads_quota", "leads_used", "emails_sent", "subscription_id",
        "subscription_end", "billing_period_start", "cashfree_customer", "created_at",
        "gmail_oauth_email", "gmail_oauth_refresh_token", "gmail_oauth_access_token",
        "gmail_oauth_access_token_expires_at", "gmail_oauth_scopes",
        "gmail_oauth_connected_at",
        "google_sub", "google_linked_at",
    }
    for field, value in fields.items():
        if field in protected:
            continue
        if field == "vertical":
            next_vertical = normalize_vertical(value)
            if next_vertical == normalize_vertical(user.vertical):
                user.vertical = next_vertical
                continue  # same workflow: plan must not change at all
            mapped_plan = equivalent_plan(next_vertical, plan_for_user(user))
            user.vertical = next_vertical
            user.plan = mapped_plan["plan_type"]
            user.plan_key = mapped_plan["id"]
            user.leads_quota = mapped_plan["leads_quota"]
            if mapped_plan["plan_type"] == PlanType.free:
                user.subscription_end = None
            # Credits and usage carry over unchanged — switching vertical
            # must not refill allowances or upgrade entitlements.
            continue
        if field in {"gmail_password", "groq_api_key"}:
            if not value and not allow_secret_clear:
                continue  # omitted/blank secret must not wipe the stored one
            setattr(user, field, sm.encrypt(value or ""))
        else:
            setattr(user, field, value)


def user_dict(user: User) -> dict:
    current_plan = plan_for_user(user)
    entitlements = entitlements_for_user(user)
    missing_setup = []
    if not user.sender_name:
        missing_setup.append("sender_profile")
    if not user.sender_email:
        missing_setup.append("sender_email")
    if not user.gmail_password and not user.gmail_oauth_refresh_token:
        missing_setup.append("gmail_connection")
    if not (user.groq_api_key or user.sender_profile):
        missing_setup.append("ai_personalization")

    return {
        "id": user.id,
        "email": user.email,
        "name": user.name,
        "email_verified": bool(user.email_verified_at),
        "vertical": normalize_vertical(user.vertical),
        "vertical_config": get_vertical_config(user.vertical),
        "plan": current_plan["plan_type"].value
        if hasattr(current_plan["plan_type"], "value")
        else current_plan["plan_type"],
        "plan_key": current_plan["id"],
        "plan_name": current_plan["name"],
        "credits": user.credits,
        "leads_quota": user.leads_quota,
        "leads_used": user.leads_used,
        "emails_sent": user.emails_sent,
        "sender_name": user.sender_name,
        "sender_email": user.sender_email,
        "sender_phone": user.sender_phone,
        "sender_linkedin": user.sender_linkedin,
        "sender_role": user.sender_role,
        "sender_profile": user.sender_profile,
        "onboarded": bool(user.sender_name and user.sender_email),
        "has_gmail_password": bool(user.gmail_password),
        "has_gmail_oauth": bool(user.gmail_oauth_refresh_token),
        "gmail_oauth_email": user.gmail_oauth_email,
        "gmail_oauth_connected_at": str(user.gmail_oauth_connected_at)
        if user.gmail_oauth_connected_at else None,
        # Send-only OAuth cannot read the inbox; reply detection needs the
        # legacy app-password fallback (see docs/GMAIL_OAUTH.md).
        "gmail_reply_detection_available": bool(user.gmail_password),
        "has_groq_api_key": bool(user.groq_api_key),
        # Sign-in methods, so Settings can adapt password/delete gating
        # for Google-only (passwordless) accounts.
        "has_password": bool(user.password_hash),
        "has_google_signin": bool(user.google_sub),
        "subscription_end": str(user.subscription_end) if user.subscription_end else None,
        "billing_period_start": str(user.billing_period_start) if user.billing_period_start else None,
        "missing_setup": missing_setup,
        "entitlements": entitlements,
    }
