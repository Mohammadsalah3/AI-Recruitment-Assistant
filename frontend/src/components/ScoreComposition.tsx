import { cx } from "@/lib/cx";

export interface ScoreParts {
  semantic: number;
  skills: number;
  experience: number;
}

const DEFAULT_WEIGHTS: ScoreParts = { semantic: 0.5, skills: 0.3, experience: 0.2 };

const PARTS: Array<{ key: keyof ScoreParts; label: string; color: string; swatch: string }> = [
  { key: "semantic", label: "Role fit", color: "bg-primary", swatch: "bg-primary" },
  { key: "skills", label: "Skills", color: "bg-slate-blue", swatch: "bg-slate-blue" },
  { key: "experience", label: "Experience", color: "bg-marigold", swatch: "bg-marigold" },
];

const clamp = (n: number) => Math.max(0, Math.min(100, n));

interface ScoreCompositionProps {
  overall: number;
  /** Each part's own score, 0-100. */
  parts: ScoreParts;
  /** The weights the run used (snapshotted on the run); defaults to the current weights. */
  weights?: Partial<ScoreParts>;
  className?: string;
}

/**
 * The overall match score drawn as the sum of its weighted parts, so a reviewer sees why a candidate
 * ranks where they do. Each segment's width is weight x part score; the empty remainder is what the
 * candidate missed.
 */
export default function ScoreComposition({ overall, parts, weights, className }: ScoreCompositionProps) {
  const w = { ...DEFAULT_WEIGHTS, ...weights };
  const description = PARTS.map(
    (p) => `${p.label} ${Math.round(clamp(parts[p.key]))} of 100, weighted ${Math.round(w[p.key] * 100)}%`
  ).join("; ");

  return (
    <div className={cx("flex items-center gap-3 sm:gap-4", className)}>
      <p className="w-12 shrink-0 text-right sm:w-16">
        <span className="text-3xl font-semibold tabular-nums tracking-tight text-ink">{Math.round(clamp(overall))}</span>
        <span className="sr-only"> out of 100 overall match</span>
      </p>
      <div className="min-w-0 flex-1">
        <div
          role="img"
          aria-label={`Overall match ${Math.round(clamp(overall))} out of 100. ${description}.`}
          className="flex h-3 w-full overflow-hidden rounded-full bg-sunken"
        >
          {PARTS.map((p) => (
            <div
              key={p.key}
              className={cx("h-full first:rounded-l-full", p.color)}
              style={{ width: `${(w[p.key] * clamp(parts[p.key])).toFixed(2)}%` }}
            />
          ))}
        </div>
        <dl className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-ink-muted">
          {PARTS.map((p) => (
            <div key={p.key} className="flex items-center gap-1.5">
              <span aria-hidden="true" className={cx("h-2 w-2 rounded-sm", p.swatch)} />
              <dt>{p.label}</dt>
              <dd className="font-semibold tabular-nums text-ink">{Math.round(clamp(parts[p.key]))}</dd>
            </div>
          ))}
        </dl>
      </div>
    </div>
  );
}
