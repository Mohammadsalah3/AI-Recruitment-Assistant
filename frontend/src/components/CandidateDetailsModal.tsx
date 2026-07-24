"use client";

import ScoreBadge from "./ScoreBadge";
import RecommendationBadge from "./RecommendationBadge";
import type { CandidateResult } from "@/types/results";

interface CandidateDetailsModalProps {
  candidate: CandidateResult | null;
  onClose: () => void;
  onAskAI: () => void;
}

export default function CandidateDetailsModal({ candidate, onClose, onAskAI }: CandidateDetailsModalProps) {
  if (!candidate) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
    >
      <div
        className="max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-xl bg-white p-6 shadow-xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold text-gray-900">{candidate.name}</h2>
            <p className="text-sm text-gray-500">{candidate.current_title || "Title not available"}</p>
            <p className="text-sm text-gray-500">Experience: {candidate.years_of_experience ?? "Unknown"}</p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="shrink-0 text-gray-400 hover:text-gray-600"
            aria-label="Close"
          >
            ✕
          </button>
        </div>

        <div className="mt-4 grid grid-cols-2 gap-4">
          <ScoreBadge label="Match Score" value={candidate.match_score} />
          <ScoreBadge label="ATS Score" value={candidate.ats_score} />
        </div>

        <div className="mt-4">
          <RecommendationBadge recommendation={candidate.recommendation} />
        </div>

        <div className="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-gray-500">Matched Skills</p>
            {candidate.strengths.length > 0 ? (
              <ul className="space-y-1 text-sm text-gray-700">
                {candidate.strengths.map((skill) => (
                  <li key={skill}>• {skill}</li>
                ))}
              </ul>
            ) : (
              <p className="text-sm text-gray-400">No standout skills identified.</p>
            )}
          </div>
          <div>
            <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-gray-500">Missing Skills</p>
            {candidate.gaps.length > 0 ? (
              <ul className="space-y-1 text-sm text-gray-700">
                {candidate.gaps.map((gap) => (
                  <li key={gap}>• {gap}</li>
                ))}
              </ul>
            ) : (
              <p className="text-sm text-gray-400">No gaps identified.</p>
            )}
          </div>
        </div>

        <div className="mt-5">
          <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-gray-500">AI Summary</p>
          <p className="text-sm text-gray-700">
            {candidate.summary || "This candidate has not been AI-analyzed yet."}
          </p>
        </div>

        <div className="mt-6 flex gap-2">
          <button
            type="button"
            onClick={onClose}
            className="flex-1 rounded-lg border border-gray-300 px-3 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
          >
            Close
          </button>
          <button
            type="button"
            onClick={onAskAI}
            className="flex-1 rounded-lg bg-indigo-600 px-3 py-2 text-sm font-medium text-white hover:bg-indigo-700"
          >
            Ask AI about this candidate
          </button>
        </div>
      </div>
    </div>
  );
}
