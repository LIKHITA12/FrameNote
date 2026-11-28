"use client";

import Link from "next/link";
import { FormEvent, useState } from "react";

import { AuthShell } from "@/components/AuthShell";
import { requestPasswordReset } from "@/lib/api";
import { Button } from "@/components/ui/Button";
import { FormField } from "@/components/ui/FormField";
import { StatusBanner } from "@/components/ui/StatusBanner";

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

const RECOVERY_STEPS = [
  { title: "Enter your email", text: "The one you use to sign in to FrameNote." },
  { title: "Open the reset link", text: "We email you a secure link that works for 30 minutes." },
  { title: "Choose a new password", text: "Then sign in and pick up where you left off." },
];

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [done, setDone] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);

    if (!EMAIL_PATTERN.test(email.trim())) {
      setError("Enter a valid email address.");
      return;
    }

    setSubmitting(true);
    try {
      await requestPasswordReset(email.trim());
      setDone(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong. Please try again.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthShell
      eyebrow="Account recovery"
      title="Reset your password"
      subtitle="Enter your account email and we'll send you a link to reset your password."
      heroTitle={
        <>
          Locked out?{" "}
          <span className="underline decoration-brand-light/50 decoration-4 underline-offset-4">Back in minutes.</span>
        </>
      }
      heroText="Your notes, summaries and exports are safe. Reset your password and everything is right where you left it."
      heroSteps={RECOVERY_STEPS}
    >
      {done ? (
        <div className="flex flex-col gap-4">
          <StatusBanner tone="success">
            If <strong>{email.trim()}</strong> is registered, a reset link is on its way. Check your inbox and spam folder.
          </StatusBanner>
          <Button type="button" variant="brand" fullWidth className="rounded-lg" onClick={() => setDone(false)}>
            Use a different email
          </Button>
        </div>
      ) : (
        <form onSubmit={onSubmit} noValidate className="flex flex-col gap-2">
          {error ? (
            <div className="mb-2">
              <StatusBanner tone="error">{error}</StatusBanner>
            </div>
          ) : null}
          <FormField
            label="Work Email"
            type="email"
            autoComplete="email"
            placeholder="alex@company.com"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            disabled={submitting}
            className="focus:!border-brand focus:!ring-brand/30"
            required
          />
          <Button type="submit" variant="brand" loading={submitting} fullWidth className="mt-1 rounded-lg">
            {submitting ? "Sending…" : "Send reset link"}
          </Button>
        </form>
      )}

      <p className="mt-6 text-center text-sm text-muted">
        Remembered it?{" "}
        <Link href="/login" className="font-semibold text-brand underline-offset-4 hover:underline">
          Back to sign in
        </Link>
      </p>
    </AuthShell>
  );
}
