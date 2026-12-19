/** Changelog entries — newest first. Honest, shippable facts only. */
export type ChangelogEntry = {
  date: string; // YYYY-MM-DD
  title: string;
  items: string[];
};

export const CHANGELOG: ChangelogEntry[] = [
  {
    date: "2026-12-20",
    title: "Completion pass: billing lifecycle, import, and compliance fixes",
    items: [
      "Bring your own leads: manual add and CSV import with dedupe and suppression checks.",
      "Paid plans are one-time monthly passes with no auto-renewal; quota and credits now reset on a real monthly cycle and expired plans return to Free cleanly.",
      "Every outbound email now carries a working unsubscribe page plus one-click List-Unsubscribe headers.",
      "Pricing shows checkout status honestly, and the Docker image now builds the real app instead of a placeholder.",
    ],
  },
  {
    date: "2026-06-12",
    title: "V2 rebuild",
    items: [
      "New light design system — one accent, hairline borders, mono email previews.",
      "Self-owned authentication with rotating sessions (Supabase removed).",
      "Lead generation now runs as background jobs with live progress.",
      "Compliance built in: unsubscribe links, suppression lists, and bounce handling on every send.",
      "Campaign sends are idempotent — a lead can never receive the same email twice.",
    ],
  },
  {
    date: "2025-12-01",
    title: "ReachFlow V1",
    items: [
      "Five-vertical workspace: job seekers, recruiters, agencies, business growth, partnerships.",
      "Multi-source lead generation with public-email enrichment.",
      "Vertical-aware AI email drafting and campaign sending via your own Gmail.",
    ],
  },
];
