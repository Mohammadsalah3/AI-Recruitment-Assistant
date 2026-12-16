import type { ReactNode } from "react";

/** The narrow, centered frame shared by the log in and create account pages. */
export default function AuthCard({ title, intro, children, footer }: { title: string; intro: ReactNode; children: ReactNode; footer: ReactNode }) {
  return (
    <div className="mx-auto max-w-sm pt-4 sm:pt-10">
      <h1 className="text-2xl font-semibold tracking-tight text-ink">{title}</h1>
      <p className="mt-1 text-sm text-ink-muted">{intro}</p>
      <div className="mt-6 rounded-panel border border-line bg-surface p-6">{children}</div>
      <p className="mt-4 text-center text-sm text-ink-muted">{footer}</p>
    </div>
  );
}
