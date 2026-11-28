"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { FormEvent, Suspense, useState } from "react";

import { AuthShell } from "@/components/AuthShell";
import { confirmPasswordReset } from "@/lib/api";
import { Button } from "@/components/ui/Button";
import { FormField } from "@/components/ui/FormField";
import { StatusBanner } from "@/components/ui/StatusBanner";

const NEW_PASSWORD_STEPS = [
  { title: "At least 8 characters", text: "Longer is stronger; a short phrase works well." },
  { title: "Make it unique", text: "Don't reuse a password from another site." },
  { title: "Sign in again", text: "Your notes and exports are waiting for you." },
];

function ResetPasswordForm() {
  const searchParams = useSearchParams();
  const token = searchParams.get("token") ?? "";
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [done, setDone] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);

    if (password.length < 8) {
      setError("Password must be at least 8 characters.");
      return;
    }
    if (password !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }
    if (!token) {
      setError("This reset link is missing its token. Request a new one.");
      return;
    }

    setSubmitting(true);
    try {
      await confirmPasswordReset(token, password);
      setDone(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to reset password.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthShell
      eyebrow="Account recovery"
      title="Choose a new password"
      subtitle="Pick a new password for your FrameNote account."
      heroTitle={
        <>
          Almost there.{" "}
          <span className="underline decoration-brand-light/50 decoration-4 underline-offset-4">Set it and go.</span>
        </>
      }
      heroText="Choose a strong new password. Once it's saved, sign in and everything is right where you left it."
      heroSteps={NEW_PASSWORD_STEPS}
    >
      {!token && !done ? (
        <div className="mb-4">
          <StatusBanner tone="warning">
            This page needs the link from your reset email.{" "}
            <Link href="/forgot-password" className="font-semibold underline">
              Request a new link
            </Link>
            .
          </StatusBanner>
        </div>
      ) : null}

      {done ? (
        <div className="flex flex-col gap-4">
          <StatusBanner tone="success">Password updated. You can now sign in with your new password.</StatusBanner>
          <Button type="button" variant="brand" fullWidth className="rounded-lg" onClick={() => (window.location.href = "/login")}>
            Go to sign in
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
            label="New password"
            type="password"
            autoComplete="new-password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            disabled={submitting}
            className="focus:!border-brand focus:!ring-brand/30"
            required
          />
          <FormField
            label="Confirm new password"
            type="password"
            autoComplete="new-password"
            value={confirmPassword}
            onChange={(event) => setConfirmPassword(event.target.value)}
            disabled={submitting}
            className="focus:!border-brand focus:!ring-brand/30"
            required
          />
          <Button type="submit" variant="brand" loading={submitting} fullWidth className="mt-1 rounded-lg">
            {submitting ? "Updating…" : "Update password"}
          </Button>
        </form>
      )}

      <p className="mt-6 text-center text-sm text-muted">
        <Link href="/login" className="font-semibold text-brand underline-offset-4 hover:underline">
          Back to sign in
        </Link>
      </p>
    </AuthShell>
  );
}

export default function ResetPasswordPage() {
  return (
    <Suspense fallback={null}>
      <ResetPasswordForm />
    </Suspense>
  );
}
