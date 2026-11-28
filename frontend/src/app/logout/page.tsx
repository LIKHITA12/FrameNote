"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { AuthShell } from "@/components/AuthShell";
import { clearSession, isAuthenticated } from "@/lib/auth";
import { Button } from "@/components/ui/Button";
import { StatusBanner } from "@/components/ui/StatusBanner";

type Step = "loading" | "confirm" | "signing-out" | "done" | "error";

const REASSURANCE = [
  { title: "Your notes are saved", text: "Summaries, key moments and PDFs stay in your account." },
  { title: "Your plan stays active", text: "Signing out doesn't change your subscription." },
  { title: "Sign in anytime", text: "Pick up exactly where you left off, on any device." },
];

const COPY: Record<Step, { title: string; subtitle: string }> = {
  loading: { title: "Sign out", subtitle: "" },
  confirm: { title: "Sign out of FrameNote?", subtitle: "You'll need to sign in again to create notes or view your history." },
  "signing-out": { title: "Signing you out…", subtitle: "This only takes a moment." },
  done: { title: "You're signed out", subtitle: "Thanks for using FrameNote. See you soon." },
  error: { title: "Couldn't sign you out", subtitle: "Something went wrong while signing out." },
};

export default function LogoutPage() {
  const router = useRouter();
  // Decided after the page loads in the browser: the session lives in browser storage, which the
  // server-rendered first paint can't see.
  const [step, setStep] = useState<Step>("loading");

  useEffect(() => {
    setStep(isAuthenticated() ? "confirm" : "done");
  }, []);

  function handleConfirm() {
    setStep("signing-out");
    try {
      // JWTs are stateless, so signing out just discards the locally stored token.
      clearSession();
      setStep("done");
    } catch {
      setStep("error");
    }
  }

  return (
    <AuthShell
      eyebrow="Sign out"
      title={COPY[step].title}
      subtitle={COPY[step].subtitle || undefined}
      heroTitle={
        <>
          See you soon.{" "}
          <span className="underline decoration-brand-light/50 decoration-4 underline-offset-4">Your notes will wait.</span>
        </>
      }
      heroText="Everything you've created in FrameNote is stored safely in your account, ready when you come back."
      heroSteps={REASSURANCE}
    >
      {step === "loading" || step === "signing-out" ? (
        <div role="status" aria-live="polite" className="flex items-center gap-3 py-2">
          <span className="h-6 w-6 animate-spin rounded-full border-2 border-brand border-t-transparent" aria-hidden="true" />
          <span className="text-sm text-muted">{step === "loading" ? "Checking your session…" : "Signing you out…"}</span>
        </div>
      ) : null}

      {step === "confirm" ? (
        <div className="flex flex-col gap-2.5 sm:flex-row">
          <Button type="button" variant="secondary" fullWidth className="rounded-lg" onClick={() => router.back()}>
            Cancel
          </Button>
          <Button type="button" variant="brand" fullWidth className="rounded-lg" onClick={handleConfirm}>
            Sign out
          </Button>
        </div>
      ) : null}

      {step === "error" ? (
        <div className="flex flex-col gap-4">
          <StatusBanner tone="error">Please try again. If it keeps happening, close the browser tab.</StatusBanner>
          <Button type="button" variant="brand" fullWidth className="rounded-lg" onClick={handleConfirm}>
            Try again
          </Button>
        </div>
      ) : null}

      {step === "done" ? (
        <div className="flex flex-col gap-4">
          <StatusBanner tone="success">You have been signed out of this browser.</StatusBanner>
          <Button type="button" variant="brand" fullWidth className="rounded-lg" onClick={() => router.push("/login")}>
            Sign in again
          </Button>
          <p className="text-center text-sm text-muted">
            New here?{" "}
            <Link href="/signup" className="font-semibold text-brand underline-offset-4 hover:underline">
              Create an account
            </Link>
          </p>
        </div>
      ) : null}
    </AuthShell>
  );
}
