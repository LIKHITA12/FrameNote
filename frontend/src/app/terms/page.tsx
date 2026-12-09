import type { Metadata } from "next";
import Link from "next/link";

import { LegalPage, Lead, List, Section } from "@/components/legal/LegalPage";
import { LEGAL } from "@/lib/legal";

export const metadata: Metadata = { title: "Terms of Service · FrameNote" };

const link = "font-semibold text-core-primary hover:underline";

export default function TermsPage() {
  return (
    <LegalPage
      title="Terms of Service"
      path="/terms"
      intro={
        <p>
          These terms are the agreement between you and {LEGAL.operator} (&ldquo;we&rdquo;, &ldquo;us&rdquo;) for
          using FrameNote. By creating an account or using FrameNote, you agree to them. Please also read our{" "}
          <Link href="/privacy" className={link}>Privacy Policy</Link> and{" "}
          <Link href="/refund-policy" className={link}>Refund &amp; Cancellation Policy</Link>.
        </p>
      }
    >
      <Section title="1. What FrameNote does">
        <p>
          FrameNote turns uploaded videos, video links and transcripts into notes: transcripts, summaries, key
          moments, chapters, action items, PDF and Markdown exports, and answers to questions about the video.
          FrameNote is in <Lead>beta</Lead>: features may change, and we may add, change or remove features over
          time.
        </p>
      </Section>

      <Section title="2. Plans and prices">
        <List
          items={[
            <>
              <Lead>Free Starter, $0:</Lead> 1 hour of uploaded or linked video per month (up to 30 minutes per
              video), 3 YouTube caption notes per month, 0.5 GB of upload storage, files kept 7 days.
            </>,
            <>
              <Lead>Solo Pro, $12 per month or $96 per year</Lead> (in India ₹399 per month or ₹3,999 per year, GST
              included): 15 hours per month (up to 2 hours per video), unlimited YouTube caption notes, full detailed
              analysis, more questions, clean PDF exports, 20 GB of upload storage, files kept 90 days.
            </>,
          ]}
        />
        <p>
          The current details are always on the Pricing &amp; Plans page in the app. Prices shown at checkout are
          the ones that apply.
        </p>
      </Section>

      <Section title="3. Payments and renewal">
        <List
          items={[
            <>
              Payments are handled by <Lead>Dodo Payments</Lead>, our merchant of record. They charge your card,
              collect applicable taxes and send your invoices, and their terms also apply to your purchase.
            </>,
            "Solo Pro renews automatically each month or year until you cancel.",
            <>
              You can cancel any time in Settings → Plan &amp; Billing → Manage billing. Refunds are covered by our{" "}
              <Link href="/refund-policy" className={link}>Refund &amp; Cancellation Policy</Link>.
            </>,
            "If we change a price, we'll tell you before your next renewal; the new price applies from that renewal.",
          ]}
        />
      </Section>

      <Section title="4. Your account">
        <List
          items={[
            "You must be 18 or older and give a real email address.",
            "Keep your password safe. You are responsible for what happens in your account.",
            "One person per account; don't share your sign-in.",
          ]}
        />
      </Section>

      <Section title="5. Your content">
        <p>
          You keep all rights to the videos, transcripts and notes in your account. You give us permission to store,
          copy and process them (including through our AI providers) only to run FrameNote for you. We don&apos;t
          use your content to train AI models.
        </p>
        <p>
          You must have the right to use anything you upload or link to. Uploaded files are deleted after your
          plan&apos;s storage period (7 days on Free, 90 days on Solo Pro); your notes stay until you delete them or
          your account.
        </p>
      </Section>

      <Section title="6. Acceptable use">
        <p>Don&apos;t use FrameNote to:</p>
        <List
          items={[
            "upload content you don't have the right to use, or that breaks the law;",
            "upload content that sexually exploits children, promotes violence or harasses others;",
            "try to break, overload, scrape or get around the limits of the service;",
            "resell FrameNote or access it in automated ways we haven't allowed.",
          ]}
        />
        <p>We may remove content or suspend accounts that break these rules.</p>
      </Section>

      <Section title="7. AI output">
        <p>
          Summaries, transcripts and answers are made by AI and can be wrong or incomplete. Check anything important
          against the original video before you rely on it, especially for legal, medical, financial or safety
          decisions.
        </p>
      </Section>

      <Section title="8. Availability and changes">
        <p>
          We work to keep FrameNote running, but we can&apos;t promise it will always be available or error-free.
          FrameNote is provided &ldquo;as is&rdquo;. Keep your own copies of anything important; you can export notes
          as PDF or Markdown at any time.
        </p>
      </Section>

      <Section title="9. Limit of liability">
        <p>
          As far as the law allows, we are not liable for indirect or consequential losses (such as lost profits or
          data), and our total liability to you is limited to the amount you paid us in the 12 months before the
          claim. Nothing here limits rights you have under consumer law that can&apos;t be limited.
        </p>
      </Section>

      <Section title="10. Ending your account">
        <p>
          You can delete your account any time in Settings. We may suspend or close accounts that break these terms,
          with notice where reasonable. If we ever shut FrameNote down, we&apos;ll give at least 30 days&apos; notice
          so you can export your notes, and refund any unused prepaid time.
        </p>
      </Section>

      <Section title="11. Changes to these terms">
        <p>
          We may update these terms. If a change is important, we&apos;ll tell you in the app or by email before it
          takes effect. Using FrameNote after that means you accept the new terms.
        </p>
      </Section>

      <Section title="12. Law and disputes">
        <p>
          These terms are governed by the laws of {LEGAL.country}. Please contact us first so we can try to solve any
          problem together.
        </p>
      </Section>
    </LegalPage>
  );
}
