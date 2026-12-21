import type { Metadata } from "next";
import Link from "next/link";

import { LegalLayout, LegalSection } from "@/components/marketing/LegalLayout";

export const metadata: Metadata = {
  title: "About ReachFlow",
  description:
    "ReachFlow is a compliant outreach tool operated by Priyam Dutta in Kolkata, India. Users send personalised outreach from their own connected Gmail, with sender identity, unsubscribe, suppression, and daily caps built in.",
  alternates: { canonical: "/about" },
};

export default function AboutPage() {
  return (
    <LegalLayout title="About ReachFlow" updated="December 2026">
      <LegalSection heading="What ReachFlow is">
        <p>
          ReachFlow is a compliant B2B outreach tool operated by Priyam Dutta, Kolkata, India.
          It helps users find publicly available business contacts and send personalised outreach
          from their own connected Gmail account — connected through Google&apos;s consent screen,
          so ReachFlow never sees or stores your Gmail password.
        </p>
        <p>
          Every send stays under the user&apos;s control: you review and approve drafts before
          anything goes out, and sending runs under your own sender identity, not from a shared
          sending pool.
        </p>
      </LegalSection>
      <LegalSection heading="Compliance built in">
        <p>
          ReachFlow is designed for focused, permission-conscious outbound — not bulk email.
          Every outbound message carries your sender identity and a working one-click unsubscribe
          link. Unsubscribed and bounced addresses are suppressed automatically so they are not
          emailed again, and daily sending caps keep volume deliberate and protect your
          inbox&apos;s reputation.
        </p>
      </LegalSection>
      <LegalSection heading="Who runs it">
        <p>
          ReachFlow is built and operated by Priyam Dutta, a software engineer based in Kolkata,
          India. There is no support department behind a ticket queue — questions reach the
          person building the product directly.
        </p>
        <p>
          You can reach us on the <Link href="/contact" className="underline underline-offset-4 hover:text-ink">contact page</Link>,
          see how plans work on the <Link href="/pricing" className="underline underline-offset-4 hover:text-ink">pricing page</Link>,
          or read our <Link href="/acceptable-use" className="underline underline-offset-4 hover:text-ink">Acceptable Use Policy</Link> for
          the rules every sender on ReachFlow agrees to.
        </p>
      </LegalSection>
    </LegalLayout>
  );
}
