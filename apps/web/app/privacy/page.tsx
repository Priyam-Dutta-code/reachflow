import type { Metadata } from "next";

import { LegalLayout, LegalSection } from "@/components/marketing/LegalLayout";

export const metadata: Metadata = {
  title: "Privacy Policy",
  description: "How ReachFlow collects, uses, and protects your data.",
  alternates: { canonical: "/privacy" },
};

export default function PrivacyPage() {
  return (
    <LegalLayout title="Privacy Policy" updated="December 2026">
      <LegalSection heading="Overview">
        <p>
          ReachFlow helps you discover publicly available business leads and run outreach
          campaigns. This policy explains what we store and how it is handled.
        </p>
      </LegalSection>
      <LegalSection heading="What we store">
        <p>
          Your account profile and sender identity, the leads and campaigns you generate, email
          activity logs (including what was sent and to whom), and any credentials you choose to
          connect. Sensitive secrets — Gmail OAuth tokens, Gmail app passwords, and API keys —
          are encrypted before they are stored and are never displayed back, even to you.
          Passwords are hashed with a
          modern algorithm (argon2id) and cannot be recovered, only reset.
        </p>
      </LegalSection>
      <LegalSection heading="Sign in with Google">
        <p>
          If you choose &ldquo;Continue with Google&rdquo; on the login or signup page,
          Google confirms your identity to ReachFlow and shares your name, email address,
          and a Google account identifier, which we store to recognise your account on
          future sign-ins. This is identity only: it does <strong>not</strong> give
          ReachFlow access to your Gmail or any other Google data, and we never see your
          Google password. Sending email from your Gmail is a separate, explicit step
          (Connect Gmail, below). You can set a ReachFlow password in Settings at any
          time and use either sign-in method.
        </p>
      </LegalSection>
      <LegalSection heading="Connect Gmail (Google OAuth)">
        <p>
          If you connect Gmail, ReachFlow asks Google for <strong>send-only</strong> access
          (the <code>gmail.send</code> permission, plus your email address to identify the
          account). That lets ReachFlow send the campaigns you create from your own Gmail
          account. ReachFlow does <strong>not</strong> request permission to read, search, or
          modify your inbox, and never sees your Google password — approval happens on
          Google&apos;s own consent screen. The access tokens Google issues are encrypted at
          rest, used only to send email you initiate, and never sold or shared. You can
          disconnect at any time in Settings (which revokes ReachFlow&apos;s access at Google)
          or from your Google Account&apos;s third-party access page. ReachFlow&apos;s use of
          information received from Google APIs adheres to the Google API Services User Data
          Policy, including the Limited Use requirements.
        </p>
        <p>
          Separately, an optional advanced fallback lets you store a Gmail app password; that
          path can also check your inbox for replies to campaigns you sent. It is off unless
          you add it yourself, and you can remove it in Settings at any time.
        </p>
      </LegalSection>
      <LegalSection heading="Lead data">
        <p>
          Leads are assembled from public sources — company websites, job boards, business
          listings, and optional third-party enrichment. ReachFlow surfaces information that is
          already publicly available and does not fabricate contact details. Recipients of your
          emails can unsubscribe with one click; suppressed addresses are never emailed again
          from your account.
        </p>
      </LegalSection>
      <LegalSection heading="Cookies & sessions">
        <p>
          We use a single, strictly necessary session cookie to keep you signed in. No
          third-party advertising trackers run on this site.
        </p>
      </LegalSection>
      <LegalSection heading="Service providers">
        <p>
          ReachFlow runs on a small set of processors: Vercel (web hosting), Render (API
          hosting), Supabase (Postgres database), Cashfree (payments), and — only when you use
          the relevant feature — Groq (AI drafting), Google (sign-in identity, your own
          Gmail for sending, and optionally Maps data), Apollo (optional lead enrichment),
          and Umami (privacy-first,
          cookie-free usage analytics). We do not sell personal data.
        </p>
      </LegalSection>
      <LegalSection heading="Retention">
        <p>
          Account, lead, campaign, and email-log data is kept while your account exists so the
          product can show your history and enforce suppression lists. Deleting your account
          removes these records from the live database; encrypted backups rotate out on their
          normal schedule.
        </p>
      </LegalSection>
      <LegalSection heading="Your choices">
        <p>
          Your data is scoped to your account. In Settings you can update your profile,
          disconnect Gmail (revoking Google access) or remove Groq/app-password credentials
          at any time, sign out of all sessions, export
          your leads and send log, or delete your account and its associated records yourself —
          no email request needed.
        </p>
      </LegalSection>
      <LegalSection heading="Contact">
        <p>
          Questions about this policy: email{" "}
          <a
            href="mailto:duttapriyam03@gmail.com"
            className="underline underline-offset-4 hover:text-ink"
          >
            duttapriyam03@gmail.com
          </a>{" "}
          or call{" "}
          <a href="tel:+918276997189" className="underline underline-offset-4 hover:text-ink">
            +91 82769 97189
          </a>
          . ReachFlow is operated by Priyam Dutta, Kolkata, India. We reply within 2 business
          days.
        </p>
      </LegalSection>
    </LegalLayout>
  );
}
