# Connect Gmail (Google OAuth, send-only) — operator runbook [HUMAN: Priyam]

ReachFlow sends campaigns through each user's own Gmail. The primary way to
connect is **Connect Gmail**: Google's OAuth consent screen, requesting only

- `openid`
- `email`
- `https://www.googleapis.com/auth/gmail.send` (**send-only**)

No inbox-read scopes are requested. Reading mail (reply detection) requires
*restricted* scopes (`gmail.readonly`, `gmail.metadata`, `gmail.modify`, …),
which trigger Google's restricted-scope verification plus an annual paid
CASA security assessment. That is deliberately deferred; reply detection
remains available only via the legacy advanced app-password fallback, and
the UI/API say so honestly for OAuth-only users.

Until the env vars below are set, the feature is **disabled-safe**: the
Connect button explains it isn't switched on, `POST
/api/integrations/gmail/connect` returns 503, and `/health` reports
`"gmail_oauth_configured": false`.

---

## 1. Create the Google Cloud project (one time, ~15 min)

1. Go to <https://console.cloud.google.com> and create a project, e.g.
   **ReachFlow** (or reuse an existing one — but a dedicated project keeps
   the 100-user unverified cap and verification separate; Google recommends
   separate projects for test vs production).
2. **APIs & Services → Library → Gmail API → Enable.**
3. **APIs & Services → OAuth consent screen** (now "Google Auth Platform"):
   - User type: **External**.
   - App name: `ReachFlow`. User support email: your monitored inbox.
   - App logo/homepage/privacy policy/terms URLs: fill what you have
     (privacy: `https://reachflow-indol.vercel.app/privacy` for now — see
     the domain note in §4).
   - **Scopes**: add `openid`, `email`, and
     `https://www.googleapis.com/auth/gmail.send`. Nothing else.
   - **Publishing status: leave in "Testing"** for now.
   - **Test users**: add your own Google account (and any early testers, up
     to 100). Only listed test users can connect while in Testing.
4. **APIs & Services → Credentials → Create credentials → OAuth client ID**:
   - Application type: **Web application**, name `ReachFlow web`.
   - **Authorized redirect URIs** — add exactly the URIs you will use:
     - Production (Vercel proxy):
       `https://reachflow-indol.vercel.app/api/proxy/api/integrations/gmail/callback`
     - Local via the web proxy: `http://localhost:3000/api/proxy/api/integrations/gmail/callback`
     - Local direct-to-API (optional):
       `http://localhost:8000/api/integrations/gmail/callback`
   - Copy the **Client ID** and **Client secret**. Never paste the secret
     into chat, git, or a screenshot — it goes only into server env vars.

> Testing-mode caveats: connections (refresh tokens) **expire after 7
> days**, so you'll need to reconnect weekly while dogfooding, and users
> see an "unverified app" warning. That's expected until verification (§4).

## 2. Set environment variables

On **Render** (API service → Environment) for production, and in `.env`
locally:

```bash
GOOGLE_CLIENT_ID=<from Google Cloud>
GOOGLE_CLIENT_SECRET=<from Google Cloud>
# Optional. Empty derives {APP_URL}/api/proxy/api/integrations/gmail/callback,
# which matches the production/local-proxy URIs above. Set it explicitly
# only for the direct-to-API local URI.
GOOGLE_REDIRECT_URI=
```

For self-host/compose, the same three vars are read from `.env`
(`compose.dev.yml` / `compose.prod.yml` pass them through).

Redeploy/restart the API, then check `GET /health` →
`"gmail_oauth_configured": true`.

## 3. Dogfood test (the real end-to-end check)

1. Log in to ReachFlow → **Settings → Integrations → Connect Gmail**.
2. Approve on Google's screen (you'll see the unverified-app warning and
   the send-only permission wording).
3. You should land back on Settings with "Gmail connected" and your address
   shown as the sending identity.
4. **Test connections** — the Gmail test refreshes the access token (no
   email sent) and should say "working".
5. Send a real campaign to a lead you control. Confirm: the email arrives
   from your Gmail, appears in your Gmail **Sent** folder, carries the
   sender footer + unsubscribe link, and one-click unsubscribe works.
6. **Disconnect** in Settings and confirm ReachFlow disappears from
   <https://myaccount.google.com/permissions>.

Only after this passes is live Gmail sending actually verified — mocked
tests alone don't prove it.

## 4. Google verification (needed before real customers at scale)

`gmail.send` is a **sensitive** scope. Without verification, a production
app shows the unverified warning and is capped at **100 new users for the
project's lifetime**. Verification needs:

- A **domain you own and can verify** in Google Search Console, hosting
  the app homepage, privacy policy, and terms. ⚠️ The current
  `reachflow-indol.vercel.app` URL cannot be domain-verified by you, so
  verification effectively requires buying a custom domain and pointing
  the app (and `APP_URL` / redirect URI) at it. This revisits the earlier
  "Vercel URL is fine, no domain" decision — no purchase has been made;
  it's Priyam's call when ready.
- A written justification for `gmail.send` (why sending from the user's
  own account is core, why a narrower scope can't work — there is none
  narrower for sending), a demo video of the consent flow, and the
  privacy policy disclosing send-only access (already updated in
  `apps/web/app/privacy/page.tsx`).
- Google review typically takes days to a few weeks with back-and-forth.
  No CASA audit is needed for send-only.

Plan: dogfood in Testing mode → buy domain when launching to customers →
submit verification early (it gates growth past 100 users) → publish.

## 5. How it behaves in the product

- **Sending**: Gmail API `users.messages.send` with the same RFC 822
  message as the SMTP path (From/To/Subject, `List-Unsubscribe` +
  `List-Unsubscribe-Post` one-click headers, compliance footer). OAuth is
  preferred when connected; the app-password SMTP path remains as fallback
  for existing users and for OAuth auth/config failures where nothing was
  sent. Ambiguous outcomes (timeout/5xx after dispatch) keep the lead
  claimed so nobody gets emailed twice.
- **Tokens**: refresh/access tokens are Fernet-encrypted at rest
  (`APP_ENCRYPTION_KEY`), never logged, never returned by the API.
  Disconnect revokes at Google and clears them. `invalid_grant` (revoked /
  Testing expiry / password change) clears the connection and asks the
  user to reconnect.
- **Reply detection**: unchanged IMAP/app-password path. OAuth-only users
  get a clear "needs the advanced fallback" message instead of a silent
  no-op. Revisit only if revenue justifies restricted-scope verification
  + annual CASA.
- **System email** (verification/reset) is separate and still uses the
  operator SMTP settings — it never goes through a user's Gmail.
