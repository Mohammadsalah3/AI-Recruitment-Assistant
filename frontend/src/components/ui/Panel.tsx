"use client";

import { useId, type ReactNode } from "react";
import { cx } from "@/lib/cx";

interface PanelProps {
  title?: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
  /** Drop the body padding, e.g. for divided lists that run edge to edge. */
  flush?: boolean;
  className?: string;
  children: ReactNode;
  as?: "section" | "div";
}

/** The one container style: a white surface with a hairline border, used once per page section. */
export function Panel({ title, description, actions, flush, className, children, as: Tag = "section" }: PanelProps) {
  const titleId = useId();
  return (
    // A titled section is a named region, so assistive tech can list and jump to it.
    <Tag aria-labelledby={title ? titleId : undefined} className={cx("rounded-panel border border-line bg-surface", className)}>
      {(title || actions) && (
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-line px-5 py-4">
          <div className="min-w-0">
            {title && (
              <h2 id={titleId} className="text-base font-semibold text-ink">
                {title}
              </h2>
            )}
            {description && <p className="mt-0.5 text-sm text-ink-muted">{description}</p>}
          </div>
          {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
        </div>
      )}
      <div className={cx(!flush && "p-5")}>{children}</div>
    </Tag>
  );
}
