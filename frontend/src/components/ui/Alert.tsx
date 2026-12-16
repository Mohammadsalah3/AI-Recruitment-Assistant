import type { ReactNode } from "react";
import { cx } from "@/lib/cx";

type Tone = "info" | "success" | "warning" | "error";

const TONES: Record<Tone, string> = {
  info: "border-info/25 bg-info-soft text-info",
  success: "border-primary/25 bg-primary-soft text-primary-hover",
  warning: "border-warning/25 bg-warning-soft text-warning",
  error: "border-danger/25 bg-danger-soft text-danger",
};

interface AlertProps {
  tone?: Tone;
  title?: string;
  children: ReactNode;
  className?: string;
}

/** Inline message. Errors are announced immediately (role="alert"); the rest politely. */
export function Alert({ tone = "info", title, children, className }: AlertProps) {
  return (
    <div
      role={tone === "error" ? "alert" : "status"}
      className={cx("rounded-control border px-4 py-3 text-sm", TONES[tone], className)}
    >
      {title && <p className="font-semibold">{title}</p>}
      <div className={cx(title && "mt-0.5")}>{children}</div>
    </div>
  );
}
