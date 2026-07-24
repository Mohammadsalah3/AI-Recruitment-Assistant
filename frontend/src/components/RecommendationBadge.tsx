const STYLES: Record<string, string> = {
  "Strongly Recommended": "bg-emerald-100 text-emerald-800 border-emerald-200",
  Recommended: "bg-blue-100 text-blue-800 border-blue-200",
  "Consider with Reservations": "bg-amber-100 text-amber-800 border-amber-200",
  "Not Recommended": "bg-rose-100 text-rose-800 border-rose-200",
};

export default function RecommendationBadge({ recommendation }: { recommendation: string | null }) {
  if (!recommendation) {
    return (
      <span className="inline-flex items-center whitespace-nowrap rounded-full border border-gray-200 bg-gray-100 px-3 py-1 text-xs font-medium text-gray-500">
        Not analyzed yet
      </span>
    );
  }

  const style = STYLES[recommendation] ?? "bg-gray-100 text-gray-700 border-gray-200";

  return (
    <span className={`inline-flex items-center whitespace-nowrap rounded-full border px-3 py-1 text-xs font-medium ${style}`}>
      {recommendation}
    </span>
  );
}
