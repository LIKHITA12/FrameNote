import type { ReactNode } from "react";

import { Logo } from "@/components/Logo";

export type AuthShellStep = { title: string; text: string };

type Props = {
  /** Small uppercase label above the form title, e.g. "Account recovery". */
  eyebrow: string;
  title: string;
  subtitle?: ReactNode;
  /** Left brand panel (hidden on small screens). */
  heroTitle: ReactNode;
  heroText: string;
  heroSteps: AuthShellStep[];
  children: ReactNode;
};

/**
 * The split "brand panel + form" layout used by the sign-in page, shared by the password-recovery
 * pages so every auth screen uses the same FrameNote palette (blue brand gradient, theme-aware form).
 */
export function AuthShell({ eyebrow, title, subtitle, heroTitle, heroText, heroSteps, children }: Props) {
  return (
    <main className="relative flex min-h-screen items-center justify-center overflow-hidden bg-canvas px-4 py-8 [font-family:Avenir_Next,Segoe_UI,Helvetica_Neue,sans-serif] sm:px-6 lg:px-10">
      <div aria-hidden="true" className="pointer-events-none absolute -left-24 -top-24 h-96 w-96 rounded-full bg-brand/10 blur-3xl" />
      <div aria-hidden="true" className="pointer-events-none absolute -bottom-24 -right-24 h-96 w-96 rounded-full bg-brand-dark/10 blur-3xl" />

      <div className="relative z-10 grid w-full max-w-5xl overflow-hidden rounded-[1.5rem] bg-surface shadow-[0_32px_80px_-32px_rgba(15,23,42,0.35)] lg:grid-cols-12">
        <section className="relative hidden min-h-[560px] flex-col justify-between overflow-hidden bg-gradient-to-br from-brand via-brand-dark to-brand-ink p-10 text-white lg:col-span-5 lg:flex">
          <div aria-hidden="true" className="pointer-events-none absolute -bottom-16 -right-16 h-64 w-64 rounded-full bg-brand-light/20 blur-3xl" />
          <div aria-hidden="true" className="pointer-events-none absolute right-0 top-0 h-48 w-48 rounded-full bg-white/10 blur-2xl" />

          <div className="relative z-10 flex flex-col gap-8">
            <Logo size={30} onDark />
            <div className="mt-2 flex flex-col gap-4">
              <h1 className="font-display text-3xl font-extrabold leading-tight tracking-tight">{heroTitle}</h1>
              <p className="text-sm leading-relaxed text-white/90">{heroText}</p>
            </div>
          </div>

          <ol className="relative z-10 mt-8 flex flex-col gap-3">
            {heroSteps.map((step, index) => (
              <li key={step.title} className="flex items-start gap-3 rounded-xl bg-white/10 p-3.5 backdrop-blur-sm">
                <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-white/15 text-xs font-bold text-brand-light">
                  {index + 1}
                </span>
                <span>
                  <span className="block text-sm font-semibold">{step.title}</span>
                  <span className="block text-xs text-white/80">{step.text}</span>
                </span>
              </li>
            ))}
          </ol>
        </section>

        <section className="flex items-center justify-center px-5 py-10 sm:px-10 lg:col-span-7 lg:min-h-[560px]">
          <div className="w-full max-w-md">
            <div className="mb-6 flex flex-col gap-1.5">
              <div className="lg:hidden">
                <Logo size={26} />
              </div>
              <div className="mt-4 flex items-center gap-2 lg:mt-0">
                <span className="h-2 w-2 animate-pulse rounded-full bg-brand" />
                <span className="text-xs font-bold uppercase tracking-widest text-brand">{eyebrow}</span>
              </div>
              <h2 className="font-display text-2xl font-bold tracking-tight text-ink">{title}</h2>
              {subtitle ? <p className="text-sm text-muted">{subtitle}</p> : null}
            </div>
            {children}
          </div>
        </section>
      </div>
    </main>
  );
}
