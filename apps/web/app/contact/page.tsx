import type { Metadata } from "next";

import { LegalLayout, LegalSection } from "@/components/marketing/LegalLayout";

export const metadata: Metadata = {
  title: "Contact ReachFlow",
  description:
    "Contact ReachFlow, operated by Priyam Dutta in Kolkata, India. Email duttapriyam03@gmail.com or call +91 82769 97189. We reply within 2 business days.",
  alternates: { canonical: "/contact" },
};

export default function ContactPage() {
  return (
    <LegalLayout title="Contact us" updated="December 2026">
      <LegalSection heading="ReachFlow">
        <p>Operated by Priyam Dutta, Kolkata, India.</p>
      </LegalSection>
      <LegalSection heading="Email">
        <p>
          <a
            href="mailto:duttapriyam03@gmail.com"
            className="underline underline-offset-4 hover:text-ink"
          >
            duttapriyam03@gmail.com
          </a>
        </p>
        <p>
          For billing or refund questions, include the email address on your ReachFlow account
          and, if you have it, the payment reference so we can find your payment quickly.
        </p>
      </LegalSection>
      <LegalSection heading="Phone">
        <p>
          <a href="tel:+918276997189" className="underline underline-offset-4 hover:text-ink">
            +91 82769 97189
          </a>
        </p>
      </LegalSection>
      <LegalSection heading="Response time">
        <p>
          We reply within 2 business days. If you already have a ReachFlow workspace, the
          feedback button inside it reaches us too.
        </p>
      </LegalSection>
    </LegalLayout>
  );
}
