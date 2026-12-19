import type { Metadata } from "next";
import Link from "next/link";

import {
  BadgeCheck,
  CreditCard,
  Inbox,
  Layers,
  PenLine,
  Repeat2,
  ShieldCheck,
  Send as SendIcon,
  UserCheck,
} from "lucide-react";

import { NewsletterRow } from "@/components/marketing/NewsletterRow";
import { SiteFooter } from "@/components/marketing/SiteFooter";
import { SiteHeader } from "@/components/marketing/SiteHeader";
import { VerticalHero } from "@/components/marketing/VerticalHero";
import { Reveal } from "@/components/Reveal";
import { buttonClasses } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { CAPABILITIES, FAQ, HOW_IT_WORKS } from "@/lib/marketing";

export const metadata: Metadata = {
  title: { absolute: "ReachFlow — find the right inboxes. Send emails that get answered." },
  description:
    "Lead discovery from named public sources, vertical-aware AI drafting, and compliant campaigns — one workspace that reshapes itself for job seekers, recruiters, agencies, growth teams, and partnerships.",
  alternates: { canonical: "/" },
};

function jsonLd() {
  return {
    "@context": "https://schema.org",
    "@graph": [
      {
        "@type": "SoftwareApplication",
        name: "ReachFlow",
        applicationCategory: "BusinessApplication",
        operatingSystem: "Web",
        description:
          "Lead discovery, AI-drafted cold email, and compliant campaigns for five outreach workflows.",
        offers: { "@type": "Offer", price: "0", priceCurrency: "INR", description: "Free plan available" },
      },
      {
        "@type": "FAQPage",
        mainEntity: FAQ.map((item) => ({
          "@type": "Question",
          name: item.q,
          acceptedAnswer: { "@type": "Answer", text: item.a },
        })),
      },
    ],
  };
}

export default function LandingPage() {
  return (
    <div className="bg-bg text-ink">
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd()) }}
      />
      <SiteHeader />

      <main id="main-content" tabIndex={-1} className="outline-none">
        {/* hero */}
        <section className="hero-backdrop mx-auto w-full max-w-6xl px-4 pt-16 sm:px-6 sm:pt-24">
          <div className="max-w-3xl">
            <span className="inline-flex items-center gap-2 rounded-full border border-accent/25 bg-accent-tint px-3.5 py-1.5 text-xs font-medium text-accent-strong">
              <span className="h-1.5 w-1.5 rounded-full bg-accent" aria-hidden="true" />
              Five workflows · one workspace
            </span>
            <h1 className="mt-6 font-display text-5xl font-semibold leading-[1.02] tracking-[-0.02em] text-ink sm:text-display lg:text-display-lg">
              Find the right inboxes.
              <br />
              Send emails that <span className="text-gradient-accent">get answered.</span>
            </h1>
            <p className="mt-6 max-w-2xl text-lg leading-8 text-muted">
              One workspace for the whole outreach loop — discover leads from public sources, draft
              emails that sound like you, and run focused campaigns. Built for five workflows: job
              search, recruiting, agencies, business growth, and partnerships.
            </p>
          </div>
          <ul className="mt-7 flex flex-wrap gap-x-5 gap-y-2 text-sm font-medium text-ink-soft" aria-label="Why teams trust ReachFlow">
            {[
              { icon: BadgeCheck, label: "Leads from named public sources" },
              { icon: UserCheck, label: "You approve every send" },
              { icon: ShieldCheck, label: "Working unsubscribe on every email" },
              { icon: CreditCard, label: "Free plan · no card required" },
            ].map((item) => (
              <li key={item.label} className="inline-flex items-center gap-1.5">
                <item.icon className="h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
                {item.label}
              </li>
            ))}
          </ul>
          <div className="mt-10">
            <VerticalHero />
          </div>
        </section>

        {/* how it works */}
        <section className="mx-auto w-full max-w-6xl px-4 pt-24 sm:px-6 sm:pt-32" aria-labelledby="how-heading">
          <p className="eyebrow">How it works</p>
          <h2 id="how-heading" className="mt-3 font-display text-3xl font-semibold tracking-tight text-ink">
            From a cold list to a sent campaign
          </h2>
          <Reveal className="mt-8 grid gap-4 md:grid-cols-3">
            {[Layers, Inbox, Repeat2].map((Icon, index) => { const item = HOW_IT_WORKS[index]; return (
              <Card key={item.step} className="card-hover p-6">
                <span className="flex items-center justify-between">
                  <span className="grid h-10 w-10 place-items-center rounded-control bg-accent-tint text-accent-strong">
                    <Icon className="h-5 w-5" aria-hidden="true" />
                  </span>
                  <span className="font-mono text-sm font-medium text-accent">{item.step}</span>
                </span>
                <h3 className="mt-4 font-display text-xl font-semibold text-ink">{item.title}</h3>
                <p className="mt-2.5 text-sm leading-7 text-ink-soft">{item.copy}</p>
              </Card>
            ); })}
          </Reveal>
        </section>

        {/* why reachflow — honest capabilities */}
        <section className="mx-auto w-full max-w-6xl px-4 pt-24 sm:px-6 sm:pt-32" aria-labelledby="why-heading">
          <div className="max-w-2xl">
            <p className="eyebrow">Why ReachFlow</p>
            <h2 id="why-heading" className="mt-3 font-display text-3xl font-semibold tracking-tight text-ink">
              What it actually does
            </h2>
            <p className="mt-3 text-body leading-7 text-muted">
              No invented numbers, no fake logos — just what the product actually does.
            </p>
          </div>
          <Reveal className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {[Layers, Inbox, PenLine, SendIcon, Repeat2, ShieldCheck].map((Icon, index) => { const item = CAPABILITIES[index]; return (
              <Card key={item.title} className="card-hover group relative overflow-hidden p-6">
                <span
                  className="pointer-events-none absolute -right-10 -top-10 h-28 w-28 rounded-full bg-accent/10 blur-2xl transition-opacity duration-300 group-hover:bg-accent/20"
                  aria-hidden="true"
                />
                <span className="relative grid h-10 w-10 place-items-center rounded-control bg-accent-tint text-accent-strong">
                  <Icon className="h-5 w-5" aria-hidden="true" />
                </span>
                <h3 className="relative mt-4 font-display text-lg font-semibold text-ink">{item.title}</h3>
                <p className="relative mt-2.5 text-sm leading-7 text-ink-soft">{item.copy}</p>
              </Card>
            ); })}
          </Reveal>
        </section>

        {/* FAQ */}
        <section className="mx-auto w-full max-w-6xl px-4 pt-24 sm:px-6 sm:pt-32" aria-labelledby="faq-heading">
          <div className="grid gap-8 lg:grid-cols-[0.8fr_1.2fr]">
            <div>
              <h2 id="faq-heading" className="font-display text-3xl font-semibold tracking-tight text-ink">
                Honest answers, before you sign up
              </h2>
            </div>
            <div className="divide-y divide-line overflow-hidden rounded-card border border-line bg-surface">
              {FAQ.map((item) => (
                <details key={item.q} className="group p-5">
                  <summary className="flex min-h-11 cursor-pointer list-none items-center justify-between gap-4 text-body font-medium text-ink">
                    {item.q}
                    <span
                      className="grid h-6 w-6 shrink-0 place-items-center rounded-full border border-line text-muted transition-transform group-open:rotate-45"
                      aria-hidden="true"
                    >
                      +
                    </span>
                  </summary>
                  <p className="mt-3 text-sm leading-7 text-ink-soft">{item.a}</p>
                </details>
              ))}
            </div>
          </div>
        </section>

        {/* newsletter capture */}
        <section className="mx-auto w-full max-w-6xl px-4 pt-24 sm:px-6 sm:pt-32">
          <NewsletterRow />
        </section>

        {/* final CTA */}
        <section className="mx-auto w-full max-w-6xl px-4 pt-12 sm:px-6 sm:pt-16">
          <Card className="flex flex-col items-start gap-6 p-8 sm:p-12 lg:flex-row lg:items-center lg:justify-between">
            <div className="max-w-xl">
              <h2 className="font-display text-3xl font-semibold tracking-tight text-ink">
                Pick a workflow and run your first outreach today.
              </h2>
              <p className="mt-3 text-body leading-7 text-muted">
                Free to start. No card. Switch workflows anytime.
              </p>
            </div>
            <div className="flex flex-wrap gap-3">
              <Link href="/signup" className={buttonClasses({ size: "lg" })}>
                Start free
              </Link>
              <Link href="/pricing" className={buttonClasses({ variant: "secondary", size: "lg" })}>
                See pricing
              </Link>
            </div>
          </Card>
        </section>
      </main>

      <SiteFooter />
    </div>
  );
}
