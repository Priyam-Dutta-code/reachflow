# ReachFlow completion report — 2026-12-20

Branch: `complete-reachflow` (from `main` @ `f50a370`). Pricing unchanged.
No custom domain, no paid services, no fabricated metrics/testimonials.

## What "complete" means here

Core loop working end to end as far as code/local verification allows:
signup/login/refresh/logout/password-reset/email-verification → onboarding →
lead generation (mocked sources in tests) **or manual/CSV import** → draft
preview → campaign create/send/follow-up → unsubscribe/suppression compliance
→ analytics; payments disabled-safe and test-mode-correct; demo, legal pages,
SEO basics, error/empty/loading states, truthful docs.

**Code-complete ≠ production-complete.** The operator-only steps at the bottom
(Cashfree KYC, SMTP, production env, support inbox, legal review) are real
blockers for charging customers and cannot be done from code.

## What was unfinished (evidence from code audit)

1. **Billing lifecycle was broken.** Free credits refilled to full on every
   authenticated request (`ensure_product_profile`), vertical switching farmed
   allowances, `leads_used` never reset monthly, buying a plan didn't reset
   usage (paying users could stay exhausted) and wiped top-up credits, and
   `subscription_end` was never enforced (expired plans never downgraded).
2. **Unsubscribe link 404'd.** Every outbound email linked to
   `/unsubscribe?token=…` but no such page existed; no RFC 8058
   `List-Unsubscribe` headers either.
3. **Analytics math wrong.** "Sent" excluded replied leads (reply rate could
   exceed 100%); daily sends counted failures and returned the oldest 30 days.
4. **Payments hardening gaps.** Second-resolution order IDs could collide; no
   `notify_url`; verify/webhook didn't cross-check amount/currency; verify
   500'd on Cashfree network errors; webhook 400'd on unknown plans (retry
   loop); UI couldn't know checkout was disabled until after a click.
5. **Docker web image was the Phase-0 stub** (`server.mjs` "dev stub" page) —
   compose never ran the real Next.js app. `compose.prod.yml` was a
   Cloudflare/Oracle skeleton. CI didn't run on `main`.
6. **Session/loading traps.** Stale refresh cookie → protected pages skeleton
   forever / login bounced to dashboard; dashboard/leads/campaigns/analytics/
   pricing skeletoned forever on fetch failure; transient network errors
   logged users out of the UI state.
7. **Pricing/checkout UX.** No current-plan state, rebuying own plan looked
   possible, "activate free" falsely implied downgrade for paid users, FAQ
   promised cancel-anytime with no such concept, chosen plan dropped at
   signup, return-from-Cashfree messaging implied payment received, SDK loaded
   after order creation (orphaned orders), no one-time-pass disclosure.
8. **No way to bring your own leads** (no manual add, no CSV import).
9. **Legal/trust gaps.** "Template, not legal advice" banner in production;
   privacy promised disconnect/export that Settings couldn't do; subprocessors
   unnamed; no consent microcopy at signup.
10. **Settings gaps.** Fields couldn't be cleared, no Gmail/Groq disconnect,
    payment-history failure claimed "no payments — free plan", no plan-end
    date, no verification status/resend.
11. **SEO/metadata.** localhost fallback URLs, sitemap `lastModified=now`,
    robots exposed app/auth pages, no favicon, duplicated "ReachFlow" titles,
    sample lead cards unlabeled, stale changelog.
12. **No frontend lint** (`next lint` unconfigured), unused `motion` dep.
13. **Migration trap found during verification:** `0001` builds fresh DBs from
    current model metadata, so a naive `0005` add-column failed on fresh
    installs with "duplicate column". `0005` is now idempotent.

## What was built/fixed

Backend (`apps/api`):

- Billing lifecycle rewrite (`services/users.py`, `models/user.py`,
  migration `0005_billing_period.py`): 30-day allowance rollover (usage reset
  + credit top-up once per window), expired-plan downgrade to Free keeping
  credits, vertical-switch farming closed, `subscription_end`/
  `billing_period_start` exposed to the UI.
- Payments (`routers/payments.py`): collision-proof order IDs, trailing-slash
  safe return URL, `notify_url` via the web proxy, amount/currency
  cross-checks on verify + webhook, 502 on provider network failure, unknown
  plan no longer retry-loops, upgrades keep top-up credits (`max`), reset
  usage, stack renewals; plans payload exposes `payments_enabled`.
- Analytics (`routers/analytics.py`): sent includes replied, daily sends count
  only successful sends, latest 30 days chronological.
- Campaigns: real clock-time validation, delete detaches leads (FK-safe).
- Compliance (`services/send_engine.py`, `routers/unsubscribe.py`): RFC 8058
  one-click headers on campaign + follow-up sends; POST accepts JSON,
  `?token=` one-click, and mail-client form posts.
- Manual lead add + CSV import API (`routers/leads.py`): `POST /api/leads`,
  `POST /api/leads/import` (≤500), email validation, in-batch + existing
  dedupe, quota reservation/refund, suppressed → `unsubscribed`,
  tenant-scoped campaign attach.
- Operability (`core/settings.py`, `main.py`, `routers/system.py`): boot
  warnings for silent feature-disablement (SMTP/Cashfree partial/cron/alert),
  `/health` exposes config **booleans only**, Cashfree env aliases
  (`sandbox`/`production`) accepted.

Frontend (`apps/web`):

- New `/unsubscribe` page (button-press confirm, distinct states, retry).
- LeadImport component (manual add + CSV parse/import with result summary)
  wired into Lead Studio; generate disabled at zero quota; capped request.
- Pricing: payments-disabled banner + disabled CTAs upfront, current-plan
  state, paid users can't fake-downgrade, one-time-pass disclosure in FAQ,
  SDK-before-order, all buttons disabled while checkout busy, other-vertical
  purchase confirms workflow switch, plan carried through signup→onboarding→
  pricing, user reloaded after payment verification, honest return messaging,
  load-error + retry.
- Auth/session: AppShell redirects to `/login?next=…` when session is gone,
  reload only clears user on 401, login/forgot-password validation, internal
  `next` only, signup consent microcopy.
- Onboarding: verification banner + resend, 3-minute generation poll timeout,
  completed-job fetch failure handled, plan param preserved, no render-phase
  navigation.
- Load-error cards with retry on dashboard (partial-failure tolerant),
  leads, campaigns, analytics; preview/clipboard error handling; campaign
  send-disabled reasons, pause/resume/activate labels, progress %.
- Settings: disconnect Gmail/Groq, clearable fields + validation,
  payment-history error state, plan end date, verification resend,
  delete-account clears session state.
- Demo: per-lead sample draft labeling, home/pricing nav, metadata,
  `?vertical=` deep links. Changelog December 2026 entry.
- SEO: production URL fallback, robots disallows app/auth, sitemap dates,
  favicon (`icon.svg`), title de-duplication, mobile Pricing link, sample
  labeling on showcase cards.
- Legal: template banner removed (review still required — see blockers),
  one-time-pass/refund terms, subprocessors + retention in privacy.
- ESLint 9 flat config (`next/core-web-vitals` + `next/typescript`), lint
  script fixed, findings fixed, unused `motion` removed; proxy returns JSON
  502 on upstream failure; Button defaults to `type="button"`; CSV export
  formula-injection neutralization.

Infra/docs:

- Real Next.js standalone `apps/web/Dockerfile` (+ `.dockerignore`), stub
  `server.mjs` deleted, `compose.prod.yml` rewritten as a self-host stack
  (Postgres/Redis/api/worker/beat/web, no Cloudflare/Oracle), beat schedule
  path fixed for non-root, CI runs on `main` + lint, `.env.example` cleaned.
- README status/test-count honesty, LAUNCH pre-launch checklist rewritten as
  operator steps, AUDIT/CUTOVER marked historical with pointers here.

Tests added: `tests/test_billing_lifecycle.py` (9), `tests/test_lead_import.py`
(3), `tests/test_audit_regressions.py` (6); send-engine fake updated for the
List-Unsubscribe parameter.

## Verification (exact commands + results)

Backend (Python 3.12.3, `apps/api/.venv`):

```text
.venv/bin/python -m pytest -q -p no:warnings   # 97 passed (79 baseline + 18 new)
.venv/bin/ruff check app tests                 # All checks passed!
alembic upgrade head (fresh SQLite)            # … 0004 -> 0005 OK
alembic downgrade -1 && alembic upgrade head   # 0005 down/up OK, current = 0005
```

Frontend (Node v24.22.1):

```text
npm run lint        # eslint . — clean, 0 errors/warnings
npm run typecheck   # tsc --noEmit — clean
npm run build       # ✓ Compiled, 32/32 static pages, /unsubscribe present
```

Live local smoke (uvicorn API on SQLite + Next standalone server, through the
web proxy): `/`, `/pricing`, `/demo`, `/terms`, `/privacy`,
`/acceptable-use`, `/changelog`, `/for/job-seekers|recruiters|agencies`,
`/login`, `/signup`, `/forgot-password`, `/unsubscribe`, `/robots.txt`,
`/sitemap.xml`, `/icon.svg` all 200; register 201 (free plan, 60 credits) →
login 200 → plans 200 with `payments_enabled:false` → create-order **503
payments_not_configured** (disabled-safe) → manual lead 201 → import
`{added:1, duplicates_skipped:1, invalid_skipped:1}` → campaign create →
analytics overview → bogus unsubscribe 400 → webhook bad signature 401 →
logout 200 → refresh-after-logout 401. `/health` reported
`payments_enabled:false, smtp_configured:false, cron_secret_set:true`.

Not verified locally: Docker compose drill (**Docker is not installed in this
VM**: `docker: command not found`), real Cashfree checkout/webhook, real SMTP
delivery, real Gmail sending, mobile/console-error browser pass. Existing
tests cover mocked generation (incl. failure quota refund), send pipeline,
follow-up entitlement, webhook signature, and auth flows.

## Backend audit addendum (same day)

An independent read-only backend audit landed after the first pass and found
critical defects the first pass missed. Fixed and regression-tested:
profile save silently upgrading paid tier (same-vertical remap + price-capped
cross-vertical mapping), re-onboarding wiping stored Gmail/Groq secrets,
payment fulfilment race (atomic claim), cross-vertical top-up arbitrage,
duplicate/free resends (claim-before-send + terminal lead statuses cannot be
resurrected), spoofable `X-Forwarded-For` rate limits (now opt-in via
`TRUST_PROXY_HEADERS`), expired plans keeping entitlements in cron paths,
paused campaigns sending, per-campaign-only daily cap (now user-level,
follow-ups included and ordered), lead deletion FK violation, weak/placeholder
secret boot checks.

Known limitations from that audit, **not** fixed in this pass — treat as the
next hardening backlog before scaling: stale `running` lead-gen job recovery
and non-atomic job claim; reply detection not scheduled and date-unfiltered;
guessed `hello@/careers@` inboxes not flagged/excluded from sending; SSRF
hardening on enrichment fetches; pending-payment reconciliation and
refund/chargeback webhooks; access-token revocation on logout/password
change; draft preview not identical to sent composition; analytics
entitlement gating; per-user timezone for send_time/daily cap; guessed-email
and AI-cache staleness. None block a first paying customer with the operator
steps below, but H2/H5/H7/H10 should land before meaningful volume.

## Remaining human-only blockers (exact steps for Priyam)

1. **Deploy**: merge/push triggers Vercel + Render builds. After deploy, open
   `https://<render-api>/health` and confirm `db:"ok"` and the `config`
   booleans; confirm Render logs show Alembic `0005` applied.
2. **Production env** (Render → service → Environment; Vercel → project →
   Settings → Environment Variables):
   `APP_URL=https://reachflow-indol.vercel.app`,
   `NEXT_PUBLIC_APP_URL=https://reachflow-indol.vercel.app` (Vercel),
   `API_INTERNAL_URL=<render api url>` (Vercel), `DATABASE_URL` (Supabase),
   `JWT_SECRET`, `APP_ENCRYPTION_KEY`, `CRON_SECRET`, `ALERT_EMAIL`,
   optional `GROQ_API_KEY`, `GOOGLE_MAPS_API_KEY`, `APOLLO_API_KEY`.
3. **SMTP** (blocks real users — sending is gated on email verification):
   set `SMTP_HOST`, `SMTP_PORT=587`, `SMTP_USER`, `SMTP_PASSWORD`,
   `MAIL_FROM` on Render; then register a test account on the live site and
   confirm the verification email arrives and the link works.
4. **Cashfree** (blocks revenue): complete merchant KYC; in the Cashfree
   dashboard copy App ID + Secret Key (test first): set `CASHFREE_APP_ID`,
   `CASHFREE_SECRET_KEY`, `CASHFREE_ENV=TEST`, `CASHFREE_WEBHOOK_SECRET` on
   Render; set webhook URL to
   `https://reachflow-indol.vercel.app/api/proxy/api/payments/webhook`;
   run a test-mode checkout end to end and confirm the plan upgrades; then
   swap to production keys + `CASHFREE_ENV=PROD` and repeat with a real
   small purchase + refund decision.
5. **Support + legal**: provide a monitored inbox (the site currently shows
   `hello@reachflow.app`, which needs forwarding or replacement), get
   Terms/Privacy/Acceptable Use reviewed, decide GST/invoicing/refund handling.
6. **Umami**: create the website, set `NEXT_PUBLIC_UMAMI_WEBSITE_ID` (and
   `NEXT_PUBLIC_UMAMI_SRC` if self-hosted) on Vercel, redeploy web.
7. **GitHub Actions secrets**: `APP_URL`, `CRON_SECRET` (cron-tick);
   `DATABASE_URL`, `BACKUP_PASSPHRASE`, `BACKUP_REMOTE`, `RCLONE_CONF`
   (backup). Run both workflows manually once; do one restore drill.
8. **Dogfood**: connect your own Gmail app password in Settings, run
   signup → generate/import → draft → send → unsubscribe on the live URL,
   plus a mobile pass. Do the timed `docker compose` drill on a
   Docker-capable machine before claiming the portability number anywhere.

## Push/deploy

Push was approved conditional on end-to-end verification (done above, within
local limits) and was attempted via the GitHub connector on 2026-12-20:
branch `complete-reachflow` was created on GitHub at `f50a370`, but the
snapshot push of the 68 changed files failed with
`403 Resource not accessible by integration` on tree creation — the Muse
GitHub App installation does not currently have contents-write access to
this repository. Nothing was pushed. To finish: grant the app write access
to `Priyam-Dutta-code/reachflow` (GitHub → Settings → Applications → Muse →
repository access/permissions) and re-run the push, or push the local branch
from a machine with credentials (`git push origin complete-reachflow`).
Note snapshot pushes cannot delete files, so the obsolete
`apps/web/server.mjs` would remain on GitHub until removed — it is
unreferenced. Merging to `main` is what triggers Vercel/Render deploys.
