"use client";

/** Vertical-aware pricing wired to the live plans payload + Cashfree
 * checkout (Phase 4 API). Disabled-safe when payments aren't configured. */
import { BadgeCheck, Check, CreditCard, ShieldCheck } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";

import { Badge } from "@/components/ui/Badge";
import { Button, buttonClasses } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { SkeletonCard } from "@/components/ui/Skeleton";
import { useToast } from "@/components/ui/Toast";
import { cn } from "@/components/ui/cn";
import { track } from "@/lib/analytics";
import { ApiError, apiFetch } from "@/lib/auth-client";
import { useAuth } from "@/lib/AuthProvider";
import { VERTICAL_LIST, getVerticalConfig, normalizeVertical, type VerticalId } from "@/lib/verticals";

type Plan = {
  id: string;
  name: string;
  amount: number;
  per: string;
  leads_quota: number;
  credits: number;
  popular?: boolean;
  features: string[];
  entitlements: {
    campaign_slots: number;
    daily_send_cap: number;
    follow_up_automation: boolean;
    reply_checks: boolean;
  };
};

type PlansPayload = { payments_enabled?: boolean; vertical: string; plans: Plan[]; credits: { id: string; name: string; amount: number; credits: number } };

declare global {
  interface Window {
    Cashfree?: (config: { mode: string }) => { checkout: (options: object) => Promise<void> };
  }
}

function loadCashfreeSdk(): Promise<void> {
  return new Promise((resolve, reject) => {
    if (window.Cashfree) return resolve();
    const script = document.createElement("script");
    script.src = "https://sdk.cashfree.com/js/v3/cashfree.js";
    script.onload = () => resolve();
    script.onerror = () => reject(new Error("Could not load the payment provider."));
    document.head.appendChild(script);
  });
}

const PRICING_FAQ = [
  {
    q: "What happens when I hit my lead quota?",
    a: "Generation pauses until the next cycle or an upgrade — your existing leads, campaigns, and data stay untouched.",
  },
  {
    q: "What are credits?",
    a: "One credit = one email send (first touches and follow-ups alike). Top-ups add credits without changing your plan.",
  },
  {
    q: "Is this a subscription that auto-renews?",
    a: "No. Each paid plan is a one-time monthly pass — no auto-debit, nothing to cancel. When the month ends you simply return to the Free plan with your account and data intact, and you can buy another month whenever you like.",
  },
  {
    q: "What happens to my credits when a plan ends?",
    a: "Credits you already have stay on your account, including top-ups. Only the plan's lead quota, campaign slots, and daily send cap return to Free levels.",
  },
];

export function PricingView() {
  const { user, reload } = useAuth();
  const { toast } = useToast();
  const router = useRouter();
  const searchParams = useSearchParams();

  const [vertical, setVertical] = useState<VerticalId>(
    normalizeVertical(searchParams.get("vertical"))
  );
  const [payload, setPayload] = useState<PlansPayload | null>(null);
  const [loadError, setLoadError] = useState(false);
  const [busyPlan, setBusyPlan] = useState<string | null>(null);
  const [reloadTick, setReloadTick] = useState(0);

  // Logged-in users land on their own workflow's pricing by default.
  useEffect(() => {
    if (user && !searchParams.get("vertical")) {
      setVertical(normalizeVertical(user.vertical));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user?.vertical]);

  useEffect(() => {
    setPayload(null);
    setLoadError(false);
    fetch(`/api/proxy/api/payments/plans?vertical=${vertical}`, { cache: "no-store" })
      .then((response) => {
        if (!response.ok) throw new Error("plans failed");
        return response.json();
      })
      .then(setPayload)
      .catch(() => setLoadError(true));
  }, [vertical, reloadTick]);

  // returning from Cashfree: ?payment=success&order_id&plan
  useEffect(() => {
    if (searchParams.get("payment") !== "success") return;
    const orderId = searchParams.get("order_id");
    const plan = searchParams.get("plan");
    if (!orderId || !plan) return;
    apiFetch("/api/payments/verify", {
      method: "POST",
      body: JSON.stringify({ order_id: orderId, plan }),
    })
      .then(async () => {
        await reload();
        toast("Payment confirmed — your workspace has been upgraded.", "success");
      })
      .catch((error) => {
        if (error instanceof ApiError && error.status === 402) {
          toast("That payment didn't complete, so nothing was charged to your plan. You can try again.", "error");
        } else {
          toast("We couldn't confirm the payment yet. If money left your account, your plan will update shortly — refresh in a moment.", "info");
        }
      });
    window.history.replaceState({}, "", `/pricing?vertical=${vertical}`);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function choosePlan(plan: Plan) {
    if (!user) {
      router.push(`/signup?vertical=${vertical}&plan=${encodeURIComponent(plan.id)}`);
      return;
    }
    if (
      user &&
      plan.amount > 0 &&
      normalizeVertical(user.vertical) !== vertical &&
      !window.confirm(
        `This plan is for the ${getVerticalConfig(vertical).label} workflow. Buying it switches your workspace to that workflow. Continue?`
      )
    ) {
      return;
    }
    setBusyPlan(plan.id);
    try {
      if (plan.amount <= 0) {
        await apiFetch("/api/auth/profile", {
          method: "PATCH",
          body: JSON.stringify({ vertical }),
        });
        toast(`You're on ${plan.name}.`, "success");
        router.push("/dashboard");
        return;
      }
      track("checkout_start", { plan: plan.id, amount: plan.amount });
      await loadCashfreeSdk();
      const order = await apiFetch<{ payment_session_id: string; cashfree_env: string }>(
        "/api/payments/create-order",
        { method: "POST", body: JSON.stringify({ plan: plan.id }) }
      );
      const cashfree = window.Cashfree!({
        mode: order.cashfree_env === "PROD" ? "production" : "sandbox",
      });
      await cashfree.checkout({ paymentSessionId: order.payment_session_id, redirectTarget: "_self" });
    } catch (error) {
      if (error instanceof ApiError && error.status === 503) {
        toast("Payments aren't configured on this deployment yet — the free plan has you covered for now.", "info");
      } else {
        toast(error instanceof Error ? error.message : "Checkout failed. Try again.", "error");
      }
    } finally {
      setBusyPlan(null);
    }
  }

  const verticalConfig = getVerticalConfig(vertical);

  return (
    <div>
      <div className="max-w-3xl">
        <p className="eyebrow">Pricing · {verticalConfig.label}</p>
        <h1 className="mt-3 font-display text-5xl font-semibold tracking-[-0.02em] text-ink sm:text-display-sm">
          {verticalConfig.pricingHeadline}
        </h1>
        <p className="mt-4 text-lg leading-8 text-muted">{verticalConfig.pricingSummary}</p>
        <ul className="mt-5 flex flex-wrap gap-x-5 gap-y-2 text-sm font-medium text-ink-soft" aria-label="Billing reassurances">
          <li className="inline-flex items-center gap-1.5">
            <CreditCard className="h-4 w-4 text-accent" aria-hidden="true" /> No card to start
          </li>
          <li className="inline-flex items-center gap-1.5">
            <ShieldCheck className="h-4 w-4 text-accent" aria-hidden="true" /> No auto-debit — paid plans are one-month passes
          </li>
          <li className="inline-flex items-center gap-1.5">
            <BadgeCheck className="h-4 w-4 text-accent" aria-hidden="true" /> Cancel anytime by simply not renewing
          </li>
        </ul>
      </div>

      {/* vertical switcher */}
      <div className="scroll-fade-x -mx-4 mt-8 flex gap-2 overflow-x-auto px-4 pb-1 sm:mx-0 sm:flex-wrap sm:px-0">
        {VERTICAL_LIST.map((item) => (
          <button
            key={item.id}
            onClick={() => setVertical(item.id)}
            aria-pressed={item.id === vertical}
            className={cn(
              "min-h-11 shrink-0 whitespace-nowrap rounded-control border px-3.5 py-2 text-sm font-medium transition-colors",
              item.id === vertical
                ? "border-accent/30 bg-accent-tint text-accent-strong"
                : "border-line bg-surface text-ink-soft hover:text-ink"
            )}
          >
            {item.label}
          </button>
        ))}
      </div>

      {payload && payload.payments_enabled === false && (
        <div className="mt-8 rounded-card border border-line bg-surface px-4 py-3 text-sm leading-6 text-ink-soft" role="status">
          Paid checkout is opening soon. The Free plan is fully usable today — no card needed —
          and anything you build now carries over when you upgrade.
        </div>
      )}

      {/* plans */}
      {loadError ? (
        <Card className="mt-8 p-6 text-center">
          <p className="text-sm leading-6 text-muted">
            We couldn&apos;t load pricing just now. Check your connection and try again.
          </p>
          <Button className="mt-4" variant="secondary" onClick={() => setReloadTick((t) => t + 1)}>
            Retry
          </Button>
        </Card>
      ) : !payload ? (
        <div className="mt-8 grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          <SkeletonCard /> <SkeletonCard /> <SkeletonCard /> <SkeletonCard />
        </div>
      ) : (
        <div className="mt-8 grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          {payload.plans.map((plan) => {
            const isFree = plan.amount <= 0;
            return (
              <Card
                key={plan.id}
                className={cn("flex flex-col p-6", (plan.popular || isFree) && "border-accent/40")}
              >
                <div className="flex items-start justify-between gap-2">
                  <h2 className="font-display text-lg font-semibold text-ink">{plan.name}</h2>
                  {isFree ? (
                    <Badge tone="accent">Start here</Badge>
                  ) : plan.popular ? (
                    <Badge tone="accent">Popular</Badge>
                  ) : null}
                </div>
                <p className="mt-3 font-display text-3xl font-semibold text-ink">
                  {isFree ? "Free" : `₹${plan.amount.toLocaleString("en-IN")}`}
                  {!isFree && <span className="text-sm font-normal text-muted">{plan.per}</span>}
                </p>
                <dl className="mt-4 space-y-1.5 border-y border-line py-3 font-mono text-body-sm text-ink-soft">
                  <div className="flex justify-between"><dt>Leads / month</dt><dd>{plan.leads_quota.toLocaleString("en-IN")}</dd></div>
                  <div className="flex justify-between"><dt>Email credits</dt><dd>{plan.credits.toLocaleString("en-IN")}</dd></div>
                  <div className="flex justify-between"><dt>Campaign slots</dt><dd>{plan.entitlements.campaign_slots}</dd></div>
                  <div className="flex justify-between"><dt>Daily send cap</dt><dd>{plan.entitlements.daily_send_cap}</dd></div>
                  <div className="flex justify-between"><dt>Auto follow-ups</dt><dd>{plan.entitlements.follow_up_automation ? "yes" : "—"}</dd></div>
                </dl>
                <ul className="mt-4 flex-1 space-y-2">
                  {plan.features.map((feature) => (
                    <li key={feature} className="flex items-start gap-2 text-body-sm leading-5 text-ink-soft">
                      <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-accent" aria-hidden="true" />
                      {feature}
                    </li>
                  ))}
                </ul>
                {!isFree && payload.payments_enabled === false && !(user && user.plan_key === plan.id) ? (
                  <Link
                    href={user ? "/dashboard" : `/signup?vertical=${vertical}&plan=${encodeURIComponent(plan.id)}`}
                    className={cn(buttonClasses({ variant: "secondary" }), "mt-5 w-full text-center")}
                  >
                    Start free — upgrade when checkout opens
                  </Link>
                ) : (
                <Button
                  variant={isFree || plan.popular ? "primary" : "secondary"}
                  className="mt-5 w-full"
                  loading={busyPlan === plan.id}
                  disabled={
                    busyPlan !== null ||
                    (user !== null && user.plan_key === plan.id) ||
                    (isFree && user !== null && user.plan !== "free") ||
                    (!isFree && payload.payments_enabled === false)
                  }
                  onClick={() => choosePlan(plan)}
                >
                  {user && user.plan_key === plan.id
                    ? "Your current plan"
                    : isFree && user && user.plan !== "free"
                      ? "Included — you return here after your paid month"
                      : isFree
                        ? "Activate free plan"
                      : payload.payments_enabled === false
                        ? "Checkout opening soon"
                        : `Choose ${plan.name}`}
                </Button>
                )}
              </Card>
            );
          })}
        </div>
      )}

      {/* side-by-side comparison (same live payload — amounts unchanged) */}
      {payload && (
        <section className="mt-12" aria-labelledby="compare-heading">
          <h2 id="compare-heading" className="font-display text-2xl font-semibold text-ink">
            Compare plans side by side
          </h2>
          <div className="scroll-fade-x mt-4 overflow-x-auto rounded-card border border-line bg-surface">
            <table className="w-full min-w-[640px] border-collapse text-left text-sm">
              <caption className="sr-only">
                Feature comparison for {verticalConfig.label} plans
              </caption>
              <thead>
                <tr className="border-b border-line">
                  <th scope="col" className="px-4 py-3.5 font-medium text-muted">Included</th>
                  {payload.plans.map((plan) => (
                    <th key={plan.id} scope="col" className="px-4 py-3.5">
                      <span className="block font-display font-semibold text-ink">{plan.name}</span>
                      <span className="block text-xs font-normal text-muted">
                        {plan.amount <= 0 ? "Free" : `₹${plan.amount.toLocaleString("en-IN")}${plan.per}`}
                      </span>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="[&_td]:px-4 [&_td]:py-3 [&_th]:px-4 [&_th]:py-3">
                {(
                  [
                    ["Leads / month", (plan: Plan) => plan.leads_quota.toLocaleString("en-IN")],
                    ["Email credits", (plan: Plan) => plan.credits.toLocaleString("en-IN")],
                    ["Campaign slots", (plan: Plan) => String(plan.entitlements.campaign_slots)],
                    ["Daily send cap", (plan: Plan) => String(plan.entitlements.daily_send_cap)],
                    ["Auto follow-ups", (plan: Plan) => (plan.entitlements.follow_up_automation ? "Included" : "—")],
                    ["Reply checks", (plan: Plan) => (plan.entitlements.reply_checks ? "Included" : "—")],
                  ] as Array<[string, (plan: Plan) => string]>
                ).map(([label, render]) => (
                  <tr key={label} className="border-b border-line last:border-0">
                    <th scope="row" className="font-medium text-ink-soft">{label}</th>
                    {payload.plans.map((plan) => (
                      <td key={plan.id} className="font-mono text-body-sm text-ink">{render(plan)}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="mt-3 text-sm leading-6 text-muted">
            Every plan includes verified leads from named public sources, AI-personalised
            drafts, send controls, and working unsubscribe links. Paid months never
            auto-renew.
          </p>
        </section>
      )}

      {/* top-up */}
      {payload && (
        <Card className="mt-6 flex flex-col gap-5 p-6 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="font-display text-xl font-semibold text-ink">{payload.credits.name}</h2>
            <p className="mt-1.5 text-sm leading-6 text-muted">
              Keep campaigns moving without changing plans — credits stack on whatever you have.
            </p>
          </div>
          <Button
            variant="secondary"
            disabled={payload.payments_enabled === false || busyPlan !== null}
            loading={busyPlan === payload.credits.id}
            onClick={() =>
              choosePlan({
                id: payload.credits.id,
                name: payload.credits.name,
                amount: payload.credits.amount,
                per: "",
                leads_quota: 0,
                credits: payload.credits.credits,
                features: [],
                entitlements: { campaign_slots: 0, daily_send_cap: 0, follow_up_automation: false, reply_checks: false },
              })
            }
          >
            {payload.payments_enabled === false
              ? "Available when checkout opens"
              : `Buy for ₹${payload.credits.amount.toLocaleString("en-IN")}`}
          </Button>
        </Card>
      )}

      {/* pricing FAQ snippet */}
      <section className="mt-16 max-w-2xl">
        <h2 className="font-display text-2xl font-semibold text-ink">Pricing questions</h2>
        <div className="mt-4 divide-y divide-line overflow-hidden rounded-card border border-line bg-surface">
          {PRICING_FAQ.map((item) => (
            <details key={item.q} className="group p-5">
              <summary className="flex min-h-11 cursor-pointer list-none items-center justify-between gap-4 text-body font-medium text-ink">
                {item.q}
                <span className="grid h-6 w-6 shrink-0 place-items-center rounded-full border border-line text-muted transition-transform group-open:rotate-45" aria-hidden="true">
                  +
                </span>
              </summary>
              <p className="mt-3 text-sm leading-7 text-ink-soft">{item.a}</p>
            </details>
          ))}
        </div>
        <Link href="/#faq-heading" className={cn(buttonClasses({ variant: "ghost", size: "sm" }), "mt-4")}>
          More questions answered on the home page
        </Link>
      </section>
    </div>
  );
}
