/**
 * THE signature element (master plan Part III): a real-shaped lead record
 * flowing into a mono-typeset drafted email. Server-renderable; the hero
 * morphs it per vertical, Lead Studio reuses the email half.
 * Sample data is labelled as such — never presented as a real customer.
 */
import { ArrowDown, BadgeCheck, CalendarClock, PencilLine, Send, ShieldCheck } from "lucide-react";

import type { Showcase } from "@/lib/marketing";

/** Animated "flow" connector — leads stream into the drafted email. */
function FlowConnector() {
  return (
    <svg width="56" height="24" viewBox="0 0 56 24" fill="none" aria-hidden="true" className="text-accent">
      <path d="M2 12 H44" stroke="currentColor" strokeWidth="2" strokeLinecap="round" className="flow-line" />
      <path d="M42 5 L52 12 L42 19" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" fill="none" />
    </svg>
  );
}

function initials(name: string): string {
  return name
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? "")
    .join("");
}

export function LeadRecordCard({ lead }: { lead: Showcase["lead"] }) {
  return (
    <div className="card-hover rounded-card border border-line bg-surface p-4 shadow-pop sm:p-5">
      <div className="flex items-center justify-between gap-3">
        <span className="text-xs font-semibold uppercase tracking-[0.14em] text-accent-strong">
          Lead record · sample
        </span>
        <span className="shrink-0 rounded-badge border border-line bg-bg px-2 py-0.5 font-mono text-caption text-muted">
          {lead.source}
        </span>
      </div>
      <div className="mt-4 flex items-center gap-3">
        <span
          className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-accent-tint font-display text-sm font-bold text-accent-strong"
          aria-hidden="true"
        >
          {initials(lead.name)}
        </span>
        <div className="min-w-0">
          <p className="truncate font-display text-lg font-semibold text-ink">{lead.name}</p>
          <p className="truncate text-body-sm text-muted">
            {lead.role} · {lead.company} · {lead.location}
          </p>
        </div>
      </div>
      <p className="mt-3.5 flex flex-wrap items-center gap-2">
        <span className="break-all rounded-control border border-line bg-bg px-2.5 py-1 font-mono text-body-sm text-ink-soft">
          {lead.email}
        </span>
        <span className="inline-flex items-center gap-1 rounded-badge bg-success-bg px-2 py-1 text-xs font-medium text-success">
          <BadgeCheck className="h-3.5 w-3.5" aria-hidden="true" /> Public source
        </span>
      </p>
      <dl className="mt-4 grid grid-cols-3 gap-2 border-t border-line pt-3.5 text-center">
        {[
          ["Source", "Named"],
          ["Route", "Verified"],
          ["Send", "Your approval"],
        ].map(([label, value]) => (
          <div key={label} className="rounded-control bg-bg px-1 py-2">
            <dt className="text-caption font-medium uppercase tracking-wide text-muted">{label}</dt>
            <dd className="mt-0.5 truncate text-body-sm font-semibold text-ink">{value}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

export function MonoEmail({ draft, sender }: { draft: Showcase["draft"]; sender?: string }) {
  return (
    <div className="card-hover rounded-card border border-line bg-surface p-4 font-mono text-body-sm leading-6 text-ink-soft shadow-pop sm:p-5">
      <div className="flex items-start justify-between gap-3 border-b border-line pb-3">
        <p className="min-w-0 text-muted">
          Subject: <span className="break-words text-ink">{draft.subject}</span>
        </p>
        <span
          className="shrink-0 rounded-badge border border-accent/25 bg-accent-tint px-1.5 py-0.5 text-micro font-medium uppercase tracking-wider text-accent-strong"
          aria-hidden="true"
        >
          draft
        </span>
      </div>
      <p className="mt-3">{draft.opening}</p>
      <p className="mt-3">{draft.body}</p>
      <p className="mt-3">{draft.cta}</p>
      <p className="mt-3 text-muted">
        Best regards,
        <br />
        {sender ?? "You"}
      </p>
      <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-line pt-3.5 font-sans" aria-hidden="true">
        <span className="inline-flex items-center gap-1.5 rounded-control bg-accent px-3 py-1.5 text-xs font-semibold text-bg">
          <Send className="h-3.5 w-3.5" /> Send now
        </span>
        <span className="inline-flex items-center gap-1.5 rounded-control border border-line bg-bg px-3 py-1.5 text-xs font-medium text-ink-soft">
          <PencilLine className="h-3.5 w-3.5" /> Edit draft
        </span>
        <span className="inline-flex items-center gap-1.5 rounded-control border border-line bg-bg px-3 py-1.5 text-xs font-medium text-ink-soft">
          <CalendarClock className="h-3.5 w-3.5" /> Schedule
        </span>
        <span className="ml-auto inline-flex items-center gap-1 text-xs text-muted">
          <ShieldCheck className="h-3.5 w-3.5 text-accent" /> Unsubscribe included
        </span>
      </div>
    </div>
  );
}

export function SignatureElement({ showcase }: { showcase: Showcase }) {
  return (
    <div className="grid items-stretch gap-3 lg:grid-cols-[1fr_auto_1.2fr]">
      <LeadRecordCard lead={showcase.lead} />
      <div className="grid place-items-center text-accent" aria-hidden="true">
        <span className="hidden lg:block">
          <FlowConnector />
        </span>
        <ArrowDown className="h-5 w-5 lg:hidden" />
      </div>
      <MonoEmail draft={showcase.draft} />
    </div>
  );
}
