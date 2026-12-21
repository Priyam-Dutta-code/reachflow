"""Environment-driven configuration, validated at boot (pydantic-settings)."""
from functools import lru_cache
from typing import Literal

from pydantic import Field, computed_field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PLACEHOLDERS = {"", "replace_me", "changeme", "change_me"}


def _normalize_db_url(url: str) -> str:
    """Accept postgres:// (Render/Supabase) and postgresql:// forms; pin the
    psycopg3 driver. SQLite URLs pass through untouched (tests)."""
    url = (url or "").strip()
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # ── Core ────────────────────────────────────────────────────────
    app_env: Literal["development", "test", "production"] = "development"
    app_url: str = "http://localhost:3000"
    api_internal_url: str = "http://localhost:8000"

    # ── Data stores ─────────────────────────────────────────────────
    database_url: str = "postgresql://reachflow:reachflow_dev@localhost:5432/reachflow"
    redis_url: str = ""  # empty = disabled (Render free mode); set in compose

    # ── Secrets ─────────────────────────────────────────────────────
    jwt_secret: str = ""
    app_encryption_key: str = ""
    cron_secret: str = ""  # protects /internal/cron/* tick endpoints

    # ── Auth tuning (Phase 3) ───────────────────────────────────────
    access_token_minutes: int = 15
    refresh_token_days: int = 30

    # ── Auth email (Phase 3) ────────────────────────────────────────
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    mail_from: str = ""
    alert_email: str = ""  # operator inbox for feedback + ops alerts

    # ── Integrations ────────────────────────────────────────────────
    groq_api_key: str = ""
    # Gmail OAuth "Connect Gmail" (send-only gmail.send scope). Disabled-safe
    # when unset: connect endpoint 503s and the UI explains. See
    # docs/GMAIL_OAUTH.md for the Google Cloud setup Priyam must do.
    google_client_id: str = ""
    google_client_secret: str = ""
    # Exact redirect URI registered in Google Cloud. Empty = derive
    # {APP_URL}/api/proxy/api/integrations/gmail/callback (web proxy path).
    google_redirect_uri: str = ""
    # "Continue with Google" sign-in reuses the same OAuth client with
    # identity-only scopes. Its callback is a different path, so this exact
    # URI must ALSO be registered in Google Cloud. Empty = derive
    # {APP_URL}/api/proxy/api/auth/google/callback (web proxy path).
    google_signin_redirect_uri_override: str = Field(
        default="", validation_alias="GOOGLE_SIGNIN_REDIRECT_URI"
    )
    google_maps_api_key: str = ""
    apollo_api_key: str = ""
    cashfree_app_id: str = ""
    cashfree_secret_key: str = ""
    cashfree_env: Literal["TEST", "PROD"] = "TEST"
    cashfree_webhook_secret: str = ""

    # ── Behavior flags ──────────────────────────────────────────────
    enable_background_worker: bool = False  # true in compose; false on Render
    enable_selenium_sources: bool = False
    allow_docs: bool | None = None  # default: docs only outside production
    # Only enable when a trusted edge proxy overwrites X-Forwarded-For;
    # otherwise clients can spoof it to bypass rate limits.
    trust_proxy_headers: bool = False

    @field_validator("database_url")
    @classmethod
    def _v_db(cls, v: str) -> str:
        return _normalize_db_url(v)

    @field_validator("cashfree_env", mode="before")
    @classmethod
    def _v_cf_env(cls, v: str) -> str:
        value = (v or "TEST").strip().upper()
        return {"SANDBOX": "TEST", "PRODUCTION": "PROD", "LIVE": "PROD"}.get(value, value)

    # ── Derived ─────────────────────────────────────────────────────
    @computed_field  # type: ignore[prop-decorator]
    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def docs_enabled(self) -> bool:
        return self.allow_docs if self.allow_docs is not None else not self.is_production

    @computed_field  # type: ignore[prop-decorator]
    @property
    def cashfree_base_url(self) -> str:
        return (
            "https://sandbox.cashfree.com/pg"
            if self.cashfree_env == "TEST"
            else "https://api.cashfree.com/pg"
        )

    @computed_field  # type: ignore[prop-decorator]
    @property
    def cors_origins(self) -> list[str]:
        origins = {"http://localhost:3000", "http://127.0.0.1:3000"}
        app_url = self.app_url.strip().rstrip("/")
        if app_url:
            origins.add(app_url)
        return sorted(origins)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def payments_enabled(self) -> bool:
        return bool(self.cashfree_app_id and self.cashfree_secret_key)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def gmail_oauth_configured(self) -> bool:
        return bool(self.google_client_id and self.google_client_secret)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def gmail_oauth_redirect_uri(self) -> str:
        if self.google_redirect_uri.strip():
            return self.google_redirect_uri.strip()
        return f"{self.app_url.rstrip('/')}/api/proxy/api/integrations/gmail/callback"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def google_signin_configured(self) -> bool:
        # Same OAuth client as Connect Gmail; identity-only scopes.
        return bool(self.google_client_id and self.google_client_secret)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def google_signin_redirect_uri(self) -> str:
        if self.google_signin_redirect_uri_override.strip():
            return self.google_signin_redirect_uri_override.strip()
        return f"{self.app_url.rstrip('/')}/api/proxy/api/auth/google/callback"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def smtp_configured(self) -> bool:
        return bool(self.smtp_user and self.smtp_password)

    def config_warnings(self) -> list[str]:
        """Non-fatal gaps that silently disable features — logged at boot
        and surfaced (as booleans only) on /health."""
        warnings: list[str] = []
        if bool(self.google_client_id) != bool(self.google_client_secret):
            warnings.append(
                "Google OAuth partially configured: set both GOOGLE_CLIENT_ID and "
                "GOOGLE_CLIENT_SECRET or neither (Connect Gmail stays disabled)"
            )
        if not self.smtp_configured:
            warnings.append("SMTP not configured: verification/reset emails will not send")
        if bool(self.cashfree_app_id) != bool(self.cashfree_secret_key):
            warnings.append("Cashfree partially configured: set both APP_ID and SECRET_KEY")
        elif self.payments_enabled and not self.cashfree_webhook_secret:
            warnings.append("CASHFREE_WEBHOOK_SECRET not set: webhook falls back to secret key")
        if not self.cron_secret:
            warnings.append("CRON_SECRET not set: scheduled sends/follow-ups will not tick")
        if not self.alert_email:
            warnings.append("ALERT_EMAIL not set: feedback/ops alerts have no inbox")
        return warnings

    def boot_problems(self) -> list[str]:
        """Hard requirements in production; warnings elsewhere."""
        problems: list[str] = []
        if self.app_encryption_key.strip().lower() in PLACEHOLDERS:
            problems.append("APP_ENCRYPTION_KEY is not set")
        if self.jwt_secret.strip().lower() in PLACEHOLDERS:
            problems.append("JWT_SECRET is not set")
        elif len(self.jwt_secret) < 32:
            problems.append("JWT_SECRET is too short (use 32+ random characters)")
        # An unset webhook secret is fine: verification falls back to the
        # Cashfree secret key (see config_warnings). Only a non-empty
        # placeholder value is a boot problem.
        webhook_secret = self.cashfree_webhook_secret.strip().lower()
        if self.payments_enabled and webhook_secret and webhook_secret in PLACEHOLDERS:
            problems.append("CASHFREE_WEBHOOK_SECRET is a placeholder")
        if self.is_production:
            if self.payments_enabled and self.cashfree_env != "PROD":
                problems.append("Cashfree credentials set but CASHFREE_ENV is not PROD")
            # APP_URL/CRON_SECRET/SMTP gaps stay boot *warnings* (see
            # config_warnings) so a misconfigured deploy still serves and
            # reports via /health instead of crash-looping.
        return problems


@lru_cache
def get_settings() -> Settings:
    return Settings()
