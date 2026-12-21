import type { Metadata } from "next";
import Link from "next/link";

import { LegalLayout, LegalSection } from "@/components/marketing/LegalLayout";

export const metadata: Metadata = {
  title: "Refund & Cancellation Policy",
  description:
    "ReachFlow paid plans are one-time monthly passes with no auto-renewal or recurring debit. Fees already paid are non-refundable except where required by law; failed plan updates are fixed or refunded.",
  alternates: { canonical: "/refund" },
};

export default function RefundPage() {
  return (
    <LegalLayout title="Refund & Cancellation Policy" updated="December 2026">
      <LegalSection heading="No auto-renewal, nothing to cancel">
        <p>
          Paid plans are one-time monthly passes and do not auto-renew, so there is no recurring
          debit to cancel. When a paid month ends, your account simply returns to the Free plan;
          your data and any remaining credits stay intact. You never need to contact us to stop a
          renewal, because there isn&apos;t one.
        </p>
      </LegalSection>
      <LegalSection heading="Refunds">
        <p>
          Fees already paid are non-refundable except where required by law. This matches the
          billing section of our{" "}
          <Link href="/terms" className="underline underline-offset-4 hover:text-ink">
            Terms of Service
          </Link>
          .
        </p>
        <p>
          One exception we always honour: if a payment succeeds but your plan or credits do not
          update, contact us and we will fix it or refund that payment in full.
        </p>
      </LegalSection>
      <LegalSection heading="How to request help with a payment">
        <p>
          Email{" "}
          <a
            href="mailto:duttapriyam03@gmail.com"
            className="underline underline-offset-4 hover:text-ink"
          >
            duttapriyam03@gmail.com
          </a>{" "}
          from the email address on your ReachFlow account, and include the payment reference if
          you have it. We reply within 2 business days.
        </p>
        <p>
          Approved refunds are returned to the original payment method through our payment
          provider, Cashfree. Once we initiate a refund, the time it takes to appear depends on
          your bank or card issuer.
        </p>
      </LegalSection>
      <LegalSection heading="Contact">
        <p>
          ReachFlow is operated by Priyam Dutta, Kolkata, India. Full contact details are on the{" "}
          <Link href="/contact" className="underline underline-offset-4 hover:text-ink">
            contact page
          </Link>
          .
        </p>
      </LegalSection>
    </LegalLayout>
  );
}
