function getScoreColor(value: number): string {
  if (value >= 80) return "bg-emerald-500";
  if (value >= 50) return "bg-amber-500";
  return "bg-rose-500";
}

interface ScoreBadgeProps {
  label: string;
  value: number | null;
}

export default function ScoreBadge({ label, value }: ScoreBadgeProps) {
  const hasValue = value !== null && value !== undefined;
  const clamped = hasValue ? Math.max(0, Math.min(100, value)) : 0;

  return (
    <div>
      <div className="mb-1 flex items-center justify-between text-sm">
        <span className="font-medium text-gray-600">{label}</span>
        <span className="font-semibold text-gray-900">{hasValue ? `${Math.round(clamped)}%` : "—"}</span>
      </div>
      <div className="h-2 w-full overflow-hidden rounded-full bg-gray-200">
        <div
          className={`h-full rounded-full ${hasValue ? getScoreColor(clamped) : "bg-gray-300"}`}
          style={{ width: `${clamped}%` }}
        />
      </div>
    </div>
  );
}
