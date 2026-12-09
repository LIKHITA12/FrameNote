import type { Metadata } from "next";
import Link from "next/link";

import { LegalPage, Lead, List, Section } from "@/components/legal/LegalPage";
import { LEGAL } from "@/lib/legal";

export const metadata: Metadata = { title: "Privacy Policy · FrameNote" };

export default function PrivacyPage() {
  return (
    <LegalPage
      title="Privacy Policy"
      path="/privacy"
      intro={
        <p>
          FrameNote turns videos into notes. This policy explains, in plain words, what we collect, why, who helps
          us process it, how long we keep it and what you can do about it. FrameNote is run by {LEGAL.operator}{" "}
          (&ldquo;we&rdquo;, &ldquo;us&rdquo;).
        </p>
      }
    >
      <Section title="1. What we collect">
        <List
          items={[
            <>
              <Lead>Account details:</Lead> your name, email address and a scrambled (hashed) version of your
              password. If you sign in with Google or Microsoft, we receive your name and email from them.
            </>,
            <>
              <Lead>Your content:</Lead> videos and transcript files you upload, video links you paste, and what
              FrameNote makes from them: transcripts, summaries, key moments, chapters, notes, clips, action items
              and your &ldquo;Ask this video&rdquo; questions and answers.
            </>,
            <>
              <Lead>Payment details:</Lead> handled by our payment partner, Dodo Payments. We never see or store
              your card number. We only receive your plan, payment status and a customer reference.
            </>,
            <>
              <Lead>Messages to us:</Lead> ratings, feedback and Contact Us messages, with the name and email you
              enter.
            </>,
            <>
              <Lead>Technical data:</Lead> your IP address and basic request logs, used to keep the service secure
              and to limit abuse.
            </>,
          ]}
        />
      </Section>

      <Section title="2. How we use it">
        <List
          items={[
            "To run FrameNote: transcribe and summarize your videos, show your notes and answer your questions.",
            "To manage your account, plan and usage limits.",
            "To send emails you need, such as password resets, and to reply to your messages.",
            "To keep the service secure, fix problems and prevent abuse.",
          ]}
        />
        <p>
          We do <Lead>not</Lead> sell your data, show ads, or use your videos and notes to train AI models.
        </p>
      </Section>

      <Section title="3. Who helps us (service providers)">
        <p>We share data only with the companies that run parts of FrameNote for us, and only what they need:</p>
        <List
          items={[
            <>
              <Lead>Groq</Lead> and <Lead>Google (Gemini)</Lead>: turn audio into text and write the summaries,
              notes and answers. They receive the audio, transcript or video link needed for each step and process
              it under their API terms.
            </>,
            <>
              <Lead>Railway</Lead>: runs our servers (Singapore region).
            </>,
            <>
              <Lead>Neon</Lead>: our database (accounts, notes, transcripts).
            </>,
            <>
              <Lead>Cloudflare</Lead>: stores uploaded files and generated PDFs (R2) and serves the website.
            </>,
            <>
              <Lead>Dodo Payments</Lead>: takes payments as merchant of record, including taxes and invoices.
            </>,
            <>
              <Lead>Resend</Lead>: sends our emails.
            </>,
            <>
              <Lead>Google and Microsoft</Lead>: only if you choose to sign in with them.
            </>,
          ]}
        />
        <p>
          These providers may process data outside your country. We may also share data if the law requires it.
        </p>
      </Section>

      <Section title="4. Sharing you control">
        <p>
          If you share a note with another FrameNote user, they can read that note. Your name and star rating (first
          name and last initial, never your email) appear in the public feedback list when you send a rating.
        </p>
      </Section>

      <Section title="5. How long we keep it">
        <List
          items={[
            <>
              <Lead>Uploaded video and transcript files:</Lead> deleted automatically 7 days after upload on Free
              Starter and 90 days after upload on Solo Pro.
            </>,
            <>
              <Lead>Notes, transcripts and chats:</Lead> kept while your account exists, so you can come back to
              them.
            </>,
            <>
              <Lead>When you delete your account</Lead> (Settings → General &amp; Profile): your account, notes,
              files, clips, chats, projects, feedback and messages are deleted right away. Server logs and backups
              may keep traces for a short time before they expire.
            </>,
            <>
              <Lead>Payment records:</Lead> kept by Dodo Payments as tax law requires.
            </>,
          ]}
        />
      </Section>

      <Section title="6. Your choices and rights">
        <List
          items={[
            "See and correct your details in Settings.",
            "Download your notes as PDF or Markdown from any note.",
            "Delete your account and data at any time in Settings.",
            <>
              Ask us what data we hold about you, or for help with any of the above, at{" "}
              <a href={`mailto:${LEGAL.contactEmail}`} className="font-semibold text-core-primary hover:underline">
                {LEGAL.contactEmail}
              </a>
              . We reply within 30 days.
            </>,
          ]}
        />
        <p>
          Depending on where you live (for example under India&apos;s Digital Personal Data Protection Act or the EU
          GDPR), you may have further rights, including complaining to your data protection authority.
        </p>
      </Section>

      <Section title="7. Cookies and browser storage">
        <p>
          We don&apos;t use advertising or tracking cookies. Your browser stores your sign-in session and display
          choices (such as dark mode) so the app works. Our payment and sign-in partners may set their own cookies
          on their pages.
        </p>
      </Section>

      <Section title="8. Security">
        <p>
          Connections are encrypted (HTTPS), passwords are hashed, and files are stored privately and only opened
          through short-lived links. No service is perfectly secure, but we work to protect your data and will tell
          you if a breach affects you.
        </p>
      </Section>

      <Section title="9. Age">
        <p>FrameNote is for people aged 18 and over. Don&apos;t create an account if you are younger.</p>
      </Section>

      <Section title="10. Changes">
        <p>
          If we change this policy, we&apos;ll update the date above and tell you in the app or by email when the
          change is important. See also our <Link href="/terms" className="font-semibold text-core-primary hover:underline">Terms of Service</Link>.
        </p>
      </Section>
    </LegalPage>
  );
}
