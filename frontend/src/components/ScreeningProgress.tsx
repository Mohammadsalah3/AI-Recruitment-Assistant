import type { ScreeningRun } from "@/types/screening";

/** Live status of a queued or running screening run. */
export default function ScreeningProgress({ run }: { run: ScreeningRun }) {
  const total = Math.max(1, Math.min(run.top_k, run.applicant_count));
  const done = Math.min(run.progress_done, total);
  const percent = Math.round((done / total) * 100);
  const label =
    run.status === "queued"
      ? "Waiting for the screening worker to start…"
      : `Analyzing candidates — ${done} of ${total} done`;

  return (
    <div className="rounded-xl border border-indigo-100 bg-indigo-50 p-4" role="status" aria-live="polite">
      <p className="text-sm font-medium text-indigo-900">{label}</p>
      <div
        className="mt-3 h-2 w-full overflow-hidden rounded-full bg-indigo-100"
        role="progressbar"
        aria-label="Screening progress"
        aria-valuemin={0}
        aria-valuemax={total}
        aria-valuenow={done}
      >
        <div
          className="h-full rounded-full bg-indigo-600 transition-[width] duration-500"
          style={{ width: `${run.status === "queued" ? 0 : percent}%` }}
        />
      </div>
      <p className="mt-2 text-xs text-indigo-700">
        You can leave this page; results are saved and will be here when you come back.
      </p>
    </div>
  );
}
