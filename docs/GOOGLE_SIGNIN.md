# Continue with Google (sign-in/sign-up) — operator notes [HUMAN: Priyam]

One-click sign-in on `/login` and `/signup`, alongside email + password.
Identity-only scopes (`openid email profile`) — signing in never grants
Gmail access; Connect Gmail (`docs/GMAIL_OAUTH.md`) stays a separate,
explicit step.

## How it works

- Same Google OAuth client as Connect Gmail (`GOOGLE_CLIENT_ID` /
  `GOOGLE_CLIENT_SECRET` on Render) — no new credentials.
- `POST /api/auth/google/start` returns a Google consent URL (signed state
  with `purpose="google_signin"` + PKCE). The browser goes to Google and
  returns to `GET /api/auth/google/callback`, which exchanges the code
  server-side, resolves the account, sets the normal `rf_refresh` cookie,
  and 303-redirects into the app (`/onboarding` for new accounts,
  `/dashboard` or a safe `next` path otherwise). Errors redirect back to
  `/login|/signup?google=error&reason=…` and the page shows a toast.
- Account resolution: known Google account id (`users.google_sub`) → that
  account; else a **verified** Google email matching an existing account
  links Google to it (password login keeps working); else a new
  passwordless account is created with the email already verified. A
  password can be set later in Settings. Unverified/missing Google emails
  and conflicting links are rejected.
- Disabled-safe: without Google credentials the button explains itself and
  `/health` reports `"google_signin_configured": false`.
- The web proxy passes OAuth callback redirects through untouched
  (`redirect: "manual"` for the two callback paths) so the refresh cookie
  and landing URL reach the browser.

## One-time Google Cloud step (required before it works live)

The sign-in callback is a **different path** from the Connect Gmail
callback, so Google needs it registered on the existing Web client:

1. <https://console.cloud.google.com> → the ReachFlow project →
   **APIs & Services → Credentials** → the existing **Web application**
   OAuth client.
2. Under **Authorized redirect URIs**, add exactly:

   ```text
   https://reachflow-indol.vercel.app/api/proxy/api/auth/google/callback
   ```

   (Keep the existing Gmail URI
   `https://reachflow-indol.vercel.app/api/proxy/api/integrations/gmail/callback`
   — both must be listed.)
3. Save. Changes can take a few minutes to propagate. Until this is done,
   Google shows a `redirect_uri_mismatch` error on the consent screen —
   email/password login is unaffected.
4. Also confirm the OAuth consent screen's scopes include `openid`,
   `email`, and `profile` (non-sensitive; no extra verification). While
   the app is in **Testing** publishing status, only listed test users can
   sign in with Google, same as Connect Gmail.

No new env vars are required. Optional override if the derived URI ever
needs to differ: `GOOGLE_SIGNIN_REDIRECT_URI` on Render (empty derives
`{APP_URL}/api/proxy/api/auth/google/callback`).

## Deploy checklist

1. Add the redirect URI above in Google Cloud.
2. Merge/deploy (Alembic `0007` adds `users.google_sub` +
   `users.google_linked_at`; runs on API boot like previous migrations).
3. Verify `/health` shows `"google_signin_configured": true`.
4. Dogfood: sign up with a fresh Google account (lands on onboarding),
   log out, sign in again (lands on dashboard), then Connect Gmail from
   Settings to confirm the send-only flow still works.
