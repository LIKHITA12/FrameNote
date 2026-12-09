import type { Metadata } from "next";

import { LegalPage, Lead, List, Section } from "@/components/legal/LegalPage";
import { LEGAL } from "@/lib/legal";

export const metadata: Metadata = { title: "Refund & Cancellation Policy · FrameNote" };

const mail = "font-semibold text-core-primary hover:underline";

export default function RefundPolicyPage() {
  return (
    <LegalPage
      title="Refund & Cancellation Policy"
      path="/refund-policy"
      intro={
        <p>
          Short version: you can cancel Solo Pro any time in a few clicks, and if it isn&apos;t right for you, ask
          within {LEGAL.refundWindowDays} days of your first payment for a full refund.
        </p>
      }
    >
      <Section title="1. How to cancel">
        <List
          items={[
            <>
              Go to <Lead>Settings → Plan &amp; Billing → Manage billing</Lead>. This opens our payment partner, Dodo
              Payments, where you choose how to cancel.
            </>,
            <>
              <Lead>Cancel at next billing date:</Lead> you keep Solo Pro until the end of the period you paid for,
              then move to Free Starter. You won&apos;t be charged again.
            </>,
            <>
              <Lead>Cancel now:</Lead> Solo Pro ends straight away and you move to Free Starter.
            </>,
            "Your notes stay in your account after you cancel. Uploaded files then follow the Free plan's 7-day storage period.",
          ]}
        />
      </Section>

      <Section title="2. Refunds">
        <List
          items={[
            <>
              <Lead>First payment:</Lead> email us within {LEGAL.refundWindowDays} days of your first Solo Pro
              payment (monthly or yearly) and we&apos;ll refund it in full, no questions asked.
            </>,
            <>
              <Lead>Renewals:</Lead> we don&apos;t refund partly used months or years after a renewal. Cancel before
              your renewal date to avoid the next charge. If you were charged by mistake (for example a renewal you
              had already cancelled, or a double charge), we&apos;ll refund it.
            </>,
            <>
              <Lead>Service problems:</Lead> if FrameNote was down or broken for a long time in your billing period,
              contact us and we&apos;ll make it right with a partial refund or extra time.
            </>,
            "Your rights under consumer law in your country are not affected by this policy.",
          ]}
        />
      </Section>

      <Section title="3. How to ask for a refund">
        <p>
          Email{" "}
          <a href={`mailto:${LEGAL.contactEmail}`} className={mail}>
            {LEGAL.contactEmail}
          </a>{" "}
          from your account&apos;s email address with the subject &ldquo;Refund&rdquo;. We reply within 3 business
          days. Approved refunds are sent by Dodo Payments to your original payment method and usually arrive within
          5–10 business days, depending on your bank.
        </p>
        <p>When a refund is made, your plan moves to Free Starter.</p>
      </Section>

      <Section title="4. Free Starter">
        <p>Free Starter costs nothing, so there is nothing to refund or cancel. You can delete your account any time.</p>
      </Section>
    </LegalPage>
  );
}
