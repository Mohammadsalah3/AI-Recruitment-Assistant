import ScoreBadge from "./ScoreBadge";
import RecommendationBadge from "./RecommendationBadge";
import type { CandidateResult } from "@/types/results";

interface CandidateCardProps {
  candidate: CandidateResult;
  onViewDetails: () => void;
  onAskAI: () => void;
}

export default function CandidateCard({ candidate, onViewDetails, onAskAI }: CandidateCardProps) {
  return (
    <div className="flex flex-col gap-4 rounded-xl border border-gray-200 bg-white p-5 shadow-sm transition-shadow hover:shadow-md">
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-3">
          <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-indigo-600 text-sm font-semibold text-white">
            #{candidate.rank}
          </span>
          <div>
            <h3 className="font-semibold text-gray-900">{candidate.name}</h3>
            <p className="text-sm text-gray-500">{candidate.current_title || "Title not available"}</p>
          </div>
        </div>
        <RecommendationBadge recommendation={candidate.recommendation} />
      </div>

      <div className="grid grid-cols-2 gap-4">
        <ScoreBadge label="Match Score" value={candidate.match_score} />
        <ScoreBadge label="ATS Score" value={candidate.ats_score} />
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <div>
          <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-gray-500">Strengths</p>
          {candidate.strengths.length > 0 ? (
            <ul className="space-y-1 text-sm text-gray-700">
              {candidate.strengths.map((skill) => (
                <li key={skill} className="flex items-center gap-1.5">
                  <span className="h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-500" />
                  {skill}
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-gray-400">—</p>
          )}
        </div>
        <div>
          <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-gray-500">Gaps</p>
          {candidate.gaps.length > 0 ? (
            <ul className="space-y-1 text-sm text-gray-700">
              {candidate.gaps.map((gap) => (
                <li key={gap} className="flex items-center gap-1.5">
                  <span className="h-1.5 w-1.5 shrink-0 rounded-full bg-rose-500" />
                  {gap}
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-gray-400">—</p>
          )}
        </div>
      </div>

      <div className="flex gap-2 pt-2">
        <button
          type="button"
          onClick={onViewDetails}
          className="flex-1 rounded-lg border border-gray-300 px-3 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
        >
          View Details
        </button>
        <button
          type="button"
          onClick={onAskAI}
          className="flex-1 rounded-lg bg-indigo-600 px-3 py-2 text-sm font-medium text-white hover:bg-indigo-700"
        >
          Ask AI
        </button>
      </div>
    </div>
  );
}
