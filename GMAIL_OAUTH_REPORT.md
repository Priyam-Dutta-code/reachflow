# Connect Gmail (OAuth, send-only) — build report — 2026-12-20

Branch: `gmail-oauth` (from `complete-reachflow` @ `0e800c4`), built in a
separate worktree while `complete-reachflow` was being pushed. Pricing
untouched. No custom domain purchased. **Not pushed** — integration happens
after the first push completes.

Priyam's decision: users connect Gmail via Google's OAuth consent screen
(send-only `gmail.send`) instead of pasting a Gmail app password. The
app-password path remains as an advanced fallback (existing users + reply
detection, which needs inbox-read scopes that are restricted/CASA
territory and deliberately deferred).

## What was built

Backend (`apps/api`):

- `services/gmail_oauth.py` — authorization-code flow for a confidential
  client: scopes exactly `openid email gmail.send`, `access_type=offline`,
  `prompt=consent`, PKCE S256 (verifier encrypted inside the signed,
  user-bound, 10-minute state JWT), code exchange, userinfo identity,
  scope-grant enforcement, missing-refresh-token handling (keep existing
  on same-account reconnect), token refresh with encrypted access-token
  cache, `invalid_grant` → clean reconnect state, revoke-on-disconnect.
  Tokens are Fernet-encrypted via the existing secret manager, never
  logged, never returned by the API.
- `api/routers/integrations.py` — `GET /api/integrations/gmail/status`,
  `POST …/connect` (returns consent URL; clean 503 when unconfigured),
  `GET …/callback` (state-validated; redirects to Settings/Onboarding with
  `?gmail=connected|error&reason=…`), `POST …/disconnect` (revokes at
  Google + clears). Rate-limited.
- Migration `0006_gmail_oauth.py` — `gmail_oauth_email`,
  `gmail_oauth_refresh_token`, `gmail_oauth_access_token`,
  `gmail_oauth_access_token_expires_at`, `gmail_oauth_scopes`,
  `gmail_oauth_connected_at` on `users` (idempotent for fresh DBs, same
  trap as 0005). Profile payloads cannot set/clear OAuth fields.
- Sending (`services/send_engine.py`): `send_email` dispatcher prefers
  Gmail API `users.messages.send` when connected, with byte-identical
  RFC 822 headers to the SMTP path (From/To/Subject, RFC 8058
  `List-Unsubscribe` + `List-Unsubscribe-Post`, compliance footer).
  Refresh-on-401 once. App-password SMTP remains the fallback — including
  when OAuth fails with an auth/config error that proves nothing was sent.
  Ambiguous outcomes (timeout/5xx after dispatch, SMTP or Gmail API) keep
  the lead claim so nobody is emailed twice; claim-before-send and
  terminal-status semantics from the completion pass are unchanged.
- Campaign send-now readiness accepts OAuth **or** app password. Reply
  check returns an honest 409 for OAuth-only users instead of silently
  no-oping. `user_dict` exposes `has_gmail_oauth`, `gmail_oauth_email`,
  `gmail_oauth_connected_at`, `gmail_reply_detection_available` (no
  tokens); `missing_setup` treats either connection as connected.
  Test-integrations checks OAuth by token refresh. Account deletion
  revokes Gmail access first (best effort).
- Config: `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`,
  `GOOGLE_REDIRECT_URI` (empty derives
  `{APP_URL}/api/proxy/api/integrations/gmail/callback`) in settings,
  `.env.example`, `compose.dev.yml`, `compose.prod.yml`; partial config
  warns at boot; `/health` adds `gmail_oauth_configured` boolean.

Frontend (`apps/web`):

- `components/GmailConnect.tsx` — primary Connect Gmail card (connected
  email, reconnect, disconnect, disabled-with-explanation state,
  send-only/reply-detection honesty copy), used in Settings and
  Onboarding step 2.
- Settings: app password demoted to an "Advanced fallback" disclosure;
  callback landing toasts with friendly reason mapping; test-connections
  covers OAuth. Onboarding offers Connect Gmail first with callback
  handling. Campaigns lock banner and first-run checklist accept either
  connection. Privacy policy discloses send-only Gmail access, encrypted
  tokens, revocability, no inbox reading, Limited Use adherence.

Docs: `docs/GMAIL_OAUTH.md` operator runbook (Google Cloud project, Gmail
API, consent screen in Testing + test users, redirect URIs, env vars,
dogfood checklist, verification path); README updated.

## Verification

```text
pytest -q            # 112 passed (97 baseline + 15 new in test_gmail_oauth.py)
ruff check app tests # clean (migration 0006 also clean)
alembic upgrade head (fresh SQLite)   # … 0005 -> 0006 OK, columns present
alembic downgrade -1 && upgrade head  # 0006 down/up OK, current = 0006 (head)
npm run lint         # clean
npm run typecheck    # clean
npm run build        # passed (settings/onboarding/privacy routes built)
```

New tests mock Google's token/userinfo/revoke/send endpoints at the httpx
layer: disabled-safe 503, send-only scope + PKCE authorization URL,
callback stores encrypted refresh token + no token leakage in `/me`,
tampered/expired state rejected before reaching Google, access-denied and
scope-not-granted, reconnect keeps existing refresh token, disconnect
revokes + clears, Gmail API send preserves unsubscribe headers/footer,
refresh-on-401 once, `invalid_grant` clears + asks reconnect, ambiguous
timeout keeps lead claimed with no credit charged and no resend, OAuth
preferred / app-password fallback selection, send-now accepts OAuth-only,
reply-check 409 honesty.

Local smoke (uvicorn + SQLite, migrated DB): `/health` reports
`gmail_oauth_configured:false`; register → status `configured:false` →
connect **503 gmail_oauth_not_configured** (disabled-safe). With dummy
local client credentials (not real): health flips to `true` and connect
returns an `accounts.google.com` URL with scope
`openid email https://www.googleapis.com/auth/gmail.send`,
`access_type=offline`, `prompt=consent`, PKCE S256, and the derived proxy
redirect URI.

**Not verified:** live Google consent, real Gmail sending, token refresh
against Google, disconnect revocation against Google — all need Priyam's
Google Cloud project (below). Do not claim live Gmail sending works until
the dogfood in `docs/GMAIL_OAUTH.md` §3 passes.

## Remaining human steps (Priyam)

1. Google Cloud: create project → enable **Gmail API** → OAuth consent
   screen **External**, scopes `openid`/`email`/`gmail.send` only, leave
   in **Testing**, add yourself as a test user → create **Web
   application** OAuth client with redirect URIs
   `https://reachflow-indol.vercel.app/api/proxy/api/integrations/gmail/callback`
   (+ localhost variants for dev). Exact clicks: `docs/GMAIL_OAUTH.md` §1.
2. Set `GOOGLE_CLIENT_ID` + `GOOGLE_CLIENT_SECRET` on Render (and `.env`
   locally). Never paste the secret in chat. Confirm `/health` shows
   `gmail_oauth_configured:true` after deploy (migration `0006` must apply).
3. Dogfood: Settings → Connect Gmail → approve → Test connections → send a
   real campaign to an address you control → confirm arrival, Sent-folder
   copy, footer/unsubscribe → disconnect and confirm revocation at
   myaccount.google.com/permissions.
4. Domain decision for verification: `gmail.send` is a sensitive scope —
   unverified production apps show a warning and cap at 100 lifetime
   users; Testing-mode tokens expire every 7 days. Google verification
   needs an owned, Search-Console-verified domain hosting homepage/
   privacy/terms, which the Vercel subdomain cannot provide. Buying a
   domain is Priyam's call (none purchased); submit verification before
   scaling past early users. No CASA audit needed for send-only; inbox
   read/reply scopes remain deferred for that reason.
