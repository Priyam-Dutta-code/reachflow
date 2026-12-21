"use client";

/**
 * "Continue with Google" — identity-only OAuth (openid/email/profile).
 * This never grants Gmail sending access; Connect Gmail stays a separate,
 * explicit step in Settings/onboarding.
 *
 * The backend mints the consent URL (signed state + PKCE) and the browser
 * navigates to Google; the callback sets the refresh cookie and redirects
 * back into the app, or to /login|/signup?google=error&reason=… which this
 * component turns into a toast.
 */
import { useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/Button";
import { useToast } from "@/components/ui/Toast";
import { apiFetch } from "@/lib/auth-client";

const CALLBACK_MESSAGES: Record<string, string> = {
  access_denied: "Google sign-in was cancelled. You can try again or use email and password.",
  email_unverified:
    "Your Google email isn't verified, so we can't sign you in with it. Verify it with Google or use email and password.",
  account_conflict:
    "This email is already linked to a different Google account. Log in with your password instead.",
  state_expired: "That sign-in link expired. Please try again.",
  state_invalid: "That sign-in link was invalid. Please try again.",
  missing_code: "Google sign-in didn't complete. Please try again.",
  google_signin_not_configured:
    "Google sign-in isn't switched on yet. Use email and password for now.",
  google_unreachable: "Couldn't reach Google. Please try again in a moment.",
  code_exchange_failed: "Google rejected the sign-in. Please try again.",
  userinfo_failed: "Couldn't confirm your Google account. Please try again.",
};

function GoogleMark() {
  return (
    <svg width="18" height="18" viewBox="0 0 48 48" aria-hidden="true" focusable="false">
      <path
        fill="#FFC107"
        d="M43.6 20.1H42V20H24v8h11.3C33.7 32.7 29.2 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.8 1.2 8 3l5.7-5.7C34.3 6.1 29.3 4 24 4 13 4 4 13 4 24s9 20 20 20 20-9 20-20c0-1.3-.1-2.6-.4-3.9z"
      />
      <path
        fill="#FF3D00"
        d="M6.3 14.7l6.6 4.8C14.7 15.1 19 12 24 12c3.1 0 5.8 1.2 8 3l5.7-5.7C34.3 6.1 29.3 4 24 4 16.3 4 9.7 8.3 6.3 14.7z"
      />
      <path
        fill="#4CAF50"
        d="M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.1 26.7 36 24 36c-5.2 0-9.6-3.3-11.3-8l-6.5 5C9.5 39.6 16.2 44 24 44z"
      />
      <path
        fill="#1976D2"
        d="M43.6 20.1H42V20H24v8h11.3c-.8 2.2-2.2 4.2-4.1 5.6l6.2 5.2C36.9 39.2 44 34 44 24c0-1.3-.1-2.6-.4-3.9z"
      />
    </svg>
  );
}

export function GoogleSignInButton({
  returnTo,
  next = "",
  vertical = "",
}: {
  returnTo: "login" | "signup";
  next?: string;
  vertical?: string;
}) {
  const { toast } = useToast();
  const [busy, setBusy] = useState(false);
  const [configured, setConfigured] = useState<boolean | null>(null);
  const handledCallback = useRef(false);

  // Disabled-safe: if the server has no Google credentials, say so up
  // front instead of sending the user into a dead end.
  useEffect(() => {
    let cancelled = false;
    apiFetch<{ configured: boolean }>("/api/auth/google/status")
      .then((status) => {
        if (!cancelled) setConfigured(status.configured);
      })
      .catch(() => {
        if (!cancelled) setConfigured(null); // unknown — let the click try
      });
    return () => {
      cancelled = true;
    };
  }, []);

  // Callback error landing (?google=error&reason=…)
  useEffect(() => {
    if (handledCallback.current) return;
    handledCallback.current = true;
    const params = new URLSearchParams(window.location.search);
    if (params.get("google") !== "error") return;
    const reason = params.get("reason") || "";
    toast(
      CALLBACK_MESSAGES[reason] || "Google sign-in didn't complete. Please try again.",
      "error"
    );
    params.delete("google");
    params.delete("reason");
    const query = params.toString();
    window.history.replaceState(
      null,
      "",
      window.location.pathname + (query ? `?${query}` : "")
    );
  }, [toast]);

  async function start() {
    setBusy(true);
    try {
      const { authorization_url } = await apiFetch<{ authorization_url: string }>(
        "/api/auth/google/start",
        {
          method: "POST",
          body: JSON.stringify({ return_to: returnTo, next, vertical }),
        }
      );
      window.location.assign(authorization_url);
    } catch (error) {
      toast(
        error instanceof Error
          ? error.message
          : "Couldn't start Google sign-in. Please try again.",
        "error"
      );
      setBusy(false);
    }
  }

  return (
    <div>
      <Button
        type="button"
        variant="secondary"
        size="lg"
        className="w-full"
        loading={busy}
        disabled={configured === false}
        onClick={start}
      >
        <GoogleMark />
        Continue with Google
      </Button>
      {configured === false && (
        <p className="mt-2 text-center text-xs leading-5 text-muted">
          Google sign-in isn&apos;t switched on yet — use email and password below.
        </p>
      )}
      <div className="my-5 flex items-center gap-3" aria-hidden="true">
        <span className="h-px flex-1 bg-line" />
        <span className="text-xs font-medium uppercase tracking-wide text-muted">or</span>
        <span className="h-px flex-1 bg-line" />
      </div>
    </div>
  );
}
