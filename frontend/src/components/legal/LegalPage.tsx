import Link from "next/link";
import type { ReactNode } from "react";

import { Logo } from "@/components/Logo";
import { LEGAL, LEGAL_LINKS } from "@/lib/legal";

/** Public page shell for the legal documents: readable without an account, as payment providers require. */
export function LegalPage({ title, path, intro, children }: { title: string; path: string; intro: ReactNode; children: ReactNode }) {
  return (
    <div className="min-h-screen bg-core-surface text-core-on-surface">
      <header className="border-b border-core-outline-variant/25 bg-core-surface-container-lowest">
        <div className="mx-auto flex max-w-3xl items-center justify-between gap-4 px-5 py-4">
          <Link href="/" aria-label="FrameNote home">
            <Logo size={28} />
          </Link>
          <Link href="/login" className="text-sm font-semibold text-core-primary hover:underline">
            Sign in
          </Link>
        </div>
      </header>

      <main className="mx-auto max-w-3xl px-5 py-10">
        <nav aria-label="Legal documents" className="mb-8 flex flex-wrap gap-2">
          {LEGAL_LINKS.map((link) => (
            <Link
              key={link.href}
              href={link.href}
              aria-current={link.href === path ? "page" : undefined}
              className={`rounded-full px-3.5 py-1.5 text-sm font-semibold transition ${
                link.href === path
                  ? "bg-core-primary text-core-on-primary"
                  : "bg-core-surface-container-low text-core-on-surface-variant hover:text-core-primary"
              }`}
            >
              {link.label}
            </Link>
          ))}
        </nav>

        <h1 className="font-display text-3xl font-bold tracking-tight">{title}</h1>
        <p className="mt-2 text-sm text-core-on-surface-variant">Effective {LEGAL.effectiveDate}</p>
        <div className="mt-6 text-[15px] leading-relaxed text-core-on-surface-variant">{intro}</div>

        <div className="mt-8 space-y-8">{children}</div>

        <p className="mt-12 border-t border-core-outline-variant/25 pt-6 text-sm text-core-on-surface-variant">
          Questions? Email{" "}
          <a href={`mailto:${LEGAL.contactEmail}`} className="font-semibold text-core-primary hover:underline">
            {LEGAL.contactEmail}
          </a>
          .
        </p>
      </main>
    </div>
  );
}

export function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="space-y-3">
      <h2 className="font-display text-xl font-bold text-core-on-surface">{title}</h2>
      <div className="space-y-3 text-[15px] leading-relaxed text-core-on-surface-variant">{children}</div>
    </section>
  );
}

export function List({ items }: { items: ReactNode[] }) {
  return (
    <ul className="list-disc space-y-1.5 pl-5">
      {items.map((item, index) => (
        <li key={index}>{item}</li>
      ))}
    </ul>
  );
}

/** Bold lead-in for a list item, e.g. <Lead>Account details</Lead> your name and email. */
export function Lead({ children }: { children: ReactNode }) {
  return <strong className="font-semibold text-core-on-surface">{children}</strong>;
}
