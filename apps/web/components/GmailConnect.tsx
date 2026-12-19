"use client";

/** Connect Gmail (Google OAuth, send-only) — primary sending connection.
 * The consent screen is Google's; ReachFlow never sees the user's Google
 * password and requests send-only access (no inbox reading). */
import { CheckCircle2, Mail, ShieldCheck } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { useToast } from "@/components/ui/Toast";
import { apiFetch, type ApiUser } from "@/lib/auth-client";

export type GmailStatus = {
  configured: boolean;
  connected: boolean;
  email: string | null;
  scopes: string[];
  send_only: boolean;
  connected_at: string | null;
  reply_detection_available: boolean;
  reply_detection_note: string | null;
};

export const GMAIL_CALLBACK_MESSAGES: Record<string, string> = {
  access_denied: "Gmail connection was cancelled on Google's screen. Nothing was connected.",
  missing_code: "Google didn't complete the connection. Please try again.",
  state_expired: "That connect link expired. Please try connecting again.",
  state_invalid: "That connect link was invalid. Please try connecting again.",
  scope_not_granted:
    "Gmail sending permission wasn't granted, so nothing was connected. Approve the send permission to continue.",
  no_refresh_token:
    "Google didn't grant offline sending access. Please reconnect and approve access.",
  code_exchange_failed: "Google rejected the sign-in. Please try again.",
  userinfo_failed: "We couldn't confirm your Google account. Please try again.",
  google_unreachable: "We couldn't reach Google. Check your connection and try again.",
  account_not_found: "Your ReachFlow session changed during connection. Log in and try again.",
};

export function GmailConnect({
  user,
  returnTo,
  onChanged,
}: {
  user: ApiUser;
  returnTo: "settings" | "onboarding";
  onChanged: () => Promise<void> | void;
}) {
  const { toast } = useToast();
  const [status, setStatus] = useState<GmailStatus | null>(null);
  const [busy, setBusy] = useState<"connect" | "disconnect" | null>(null);

  const loadStatus = useCallback(async () => {
    try {
      setStatus(await apiFetch<GmailStatus>("/api/integrations/gmail/status"));
    } catch {
      // Fall back to the profile payload so the card still renders honestly.
      setStatus({
        configured: true,
        connected: user.has_gmail_oauth,
        email: user.gmail_oauth_email,
        scopes: [],
        send_only: true,
        connected_at: user.gmail_oauth_connected_at,
        reply_detection_available: user.gmail_reply_detection_available,
        reply_detection_note: null,
      });
    }
  }, [user.has_gmail_oauth, user.gmail_oauth_email, user.gmail_oauth_connected_at, user.gmail_reply_detection_available]);

  useEffect(() => {
    void loadStatus();
  }, [loadStatus]);

  async function connect() {
    setBusy("connect");
    try {
      const { authorization_url } = await apiFetch<{ authorization_url: string }>(
        "/api/integrations/gmail/connect",
        { method: "POST", body: JSON.stringify({ return_to: returnTo }) }
      );
      window.location.assign(authorization_url);
    } catch (error) {
      toast(error instanceof Error ? error.message : "Could not start Gmail connection.", "error");
      setBusy(null);
    }
  }

  async function disconnect() {
    setBusy("disconnect");
    try {
      await apiFetch("/api/integrations/gmail/disconnect", { method: "POST" });
      await loadStatus();
      await onChanged();
      toast("Gmail disconnected and access revoked at Google.", "success");
    } catch (error) {
      toast(error instanceof Error ? error.message : "Disconnect failed.", "error");
    } finally {
      setBusy(null);
    }
  }

  const connected = status?.connected ?? user.has_gmail_oauth;
  const email = status?.email ?? user.gmail_oauth_email;
  const configured = status?.configured ?? true;

  return (
    <div className="rounded-card border border-line bg-bg p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex min-w-0 items-start gap-3">
          <span className="grid h-10 w-10 shrink-0 place-items-center rounded-control bg-accent-tint text-accent-strong">
            <Mail className="h-5 w-5" aria-hidden="true" />
          </span>
          <div className="min-w-0">
            <p className="flex flex-wrap items-center gap-2 text-sm font-semibold text-ink">
              Gmail
              <Badge tone={connected ? "success" : "neutral"}>
                {connected ? "Connected" : "Not connected"}
              </Badge>
            </p>
            {connected ? (
              <p className="mt-1 flex items-center gap-1.5 text-sm text-muted">
                <CheckCircle2 className="h-4 w-4 shrink-0 text-success" aria-hidden="true" />
                <span className="truncate">
                  Sending as {email || "your Gmail account"} — send-only access, no inbox reading.
                </span>
              </p>
            ) : (
              <p className="mt-1 text-sm leading-6 text-muted">
                Connect your Gmail so campaigns send from your own inbox. Google asks for
                permission on its own screen — ReachFlow never sees your password and can
                only send, never read your inbox.
              </p>
            )}
          </div>
        </div>
        <div className="flex shrink-0 flex-wrap gap-2">
          {connected ? (
            <>
              <Button variant="secondary" size="sm" loading={busy === "connect"} onClick={() => void connect()}>
                Reconnect
              </Button>
              <Button variant="ghost" size="sm" loading={busy === "disconnect"} onClick={() => void disconnect()}>
                Disconnect
              </Button>
            </>
          ) : (
            <Button size="sm" loading={busy === "connect"} disabled={!configured} onClick={() => void connect()}>
              Connect Gmail
            </Button>
          )}
        </div>
      </div>

      {!configured && !connected && (
        <p className="mt-3 rounded-control border border-warning/25 bg-warning-bg px-3 py-2 text-body-sm leading-5 text-warning">
          Connect Gmail isn&apos;t switched on for this workspace yet. You can use the advanced
          app-password fallback below in the meantime.
        </p>
      )}
      {connected && status && !status.reply_detection_available && (
        <p className="mt-3 flex items-start gap-1.5 text-body-sm leading-5 text-muted">
          <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          Reply detection stays off with send-only access — it needs inbox reading, which
          ReachFlow doesn&apos;t request. The advanced app-password fallback can enable it.
        </p>
      )}
    </div>
  );
}
