"use client";

/**
 * Public unsubscribe landing — the URL in every outbound email footer.
 * Deliberately requires a button press (not auto-submit on load) so mail
 * scanners/prefetchers can't unsubscribe people by fetching the link.
 * Mail clients that support RFC 8058 one-click POST to the API endpoint
 * in the List-Unsubscribe header instead.
 */
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";

type State = "ready" | "working" | "done" | "invalid" | "error";

function UnsubscribeInner() {
  const searchParams = useSearchParams();
  const token = searchParams.get("token") || "";
  const [state, setState] = useState<State>(token ? "ready" : "invalid");
  const [email, setEmail] = useState("");

  async function confirm() {
    setState("working");
    try {
      const response = await fetch("/api/proxy/api/unsubscribe", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ token }),
      });
      const body = (await response.json().catch(() => null)) as { email?: string } | null;
      if (response.ok) {
        setEmail(body?.email || "");
        setState("done");
      } else if (response.status === 400) {
        setState("invalid");
      } else {
        setState("error");
      }
    } catch {
      setState("error");
    }
  }

  return (
    <div className="grid min-h-dvh place-items-center bg-bg px-4">
      <Card className="w-full max-w-md p-6 sm:p-8">
        <Link href="/" className="font-display text-xl font-semibold text-ink">
          ReachFlow
        </Link>
        <h1 className="mt-6 font-display text-2xl font-semibold text-ink">Unsubscribe</h1>

        {(state === "ready" || state === "working") && (
          <div className="mt-6 space-y-4">
            <p className="text-sm leading-6 text-muted">
              Confirm and this sender will not email you again. The address is added to their
              suppression list immediately.
            </p>
            <Button className="w-full" loading={state === "working"} onClick={confirm}>
              Yes, unsubscribe me
            </Button>
          </div>
        )}

        {state === "done" && (
          <div className="mt-6 space-y-4" role="status">
            <div className="rounded-card border border-success/25 bg-success-bg px-4 py-4 text-sm leading-6 text-success">
              You&apos;re unsubscribed{email ? ` (${email})` : ""}. You won&apos;t receive further
              emails from this sender.
            </div>
            <p className="text-sm leading-6 text-muted">
              Sent with ReachFlow — outreach with a working unsubscribe on every email.
            </p>
          </div>
        )}

        {state === "invalid" && (
          <div className="mt-6 rounded-card border border-danger/25 bg-danger-bg px-4 py-4 text-sm leading-6 text-danger" role="alert">
            This unsubscribe link is invalid or incomplete. Open the link from the email again,
            or reply to the sender asking to be removed.
          </div>
        )}

        {state === "error" && (
          <div className="mt-6 space-y-4">
            <div className="rounded-card border border-danger/25 bg-danger-bg px-4 py-4 text-sm leading-6 text-danger" role="alert">
              Something went wrong on our side. Please try again in a moment.
            </div>
            <Button className="w-full" onClick={confirm}>
              Try again
            </Button>
          </div>
        )}
      </Card>
    </div>
  );
}

export default function UnsubscribePage() {
  return (
    <Suspense>
      <UnsubscribeInner />
    </Suspense>
  );
}
