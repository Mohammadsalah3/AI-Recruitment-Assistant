import type { ScreeningRun } from "@/types/screening";

/** Live status of a queued or running screening run. */
export default function ScreeningProgress({ run }: { run: ScreeningRun }) {
  const total = Math.max(1, Math.min(run.top_k, run.applicant_count));
  const done = Math.min(run.progress_done, total);
  const percent = run.status === "queued" ? 0 : Math.round((done / total) * 100);

  return (
    <div role="status" aria-live="polite">
      <div className="flex items-baseline justify-between gap-3 text-sm">
        <p className="font-semibold text-ink">
          {run.status === "queued" ? "Waiting to start" : "Analyzing the top candidates"}
        </p>
        <p className="tabular-nums text-ink-muted">
          {done} of {total}
        </p>
      </div>
      <div
        role="progressbar"
        aria-label="Screening progress"
        aria-valuemin={0}
        aria-valuemax={total}
        aria-valuenow={done}
        className="mt-2 h-2 w-full overflow-hidden rounded-full bg-sunken"
      >
        <div className="h-full rounded-full bg-primary transition-[width] duration-500" style={{ width: `${percent}%` }} />
      </div>
      <p className="mt-2 text-xs text-ink-subtle">Results are saved as they finish, so you can leave this page and come back.</p>
    </div>
  );
}
