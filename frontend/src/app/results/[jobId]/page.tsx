"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import CandidateCard from "@/components/CandidateCard";
import CandidateDetailsModal from "@/components/CandidateDetailsModal";
import LoadingSpinner from "@/components/LoadingSpinner";
import EmptyState from "@/components/EmptyState";
import RequireRole from "@/components/RequireRole";
import { ApiError, getJobResults } from "@/services/api";
import type { CandidateResult, JobResultsResponse } from "@/types/results";

function ResultsPage() {
  const params = useParams<{ jobId: string }>();
  const searchParams = useSearchParams();
  const router = useRouter();
  const jobId = Number(params.jobId);
  const topK = searchParams.get("top_k");

  // Each response is tagged with the request it answers, so a change of job/top_k shows the
  // loading state again without resetting state synchronously inside the effect.
  const requestKey = `${jobId}:${topK ?? ""}`;
  const [loaded, setLoaded] = useState<{ key: string; data: JobResultsResponse | null; error: string | null } | null>(
    null
  );
  const [selectedCandidate, setSelectedCandidate] = useState<CandidateResult | null>(null);

  useEffect(() => {
    let isMounted = true;
    getJobResults(jobId, topK ? Number(topK) : undefined)
      .then((response) => {
        if (isMounted) setLoaded({ key: requestKey, data: response, error: null });
      })
      .catch((err) => {
        if (isMounted) {
          setLoaded({
            key: requestKey,
            data: null,
            error: err instanceof ApiError ? err.message : "Failed to load results.",
          });
        }
      });

    return () => {
      isMounted = false;
    };
  }, [jobId, topK, requestKey]);

  const isLoading = loaded?.key !== requestKey;
  const data = isLoading ? null : loaded.data;
  const error = isLoading ? null : loaded.error;

  function goToChat(candidateId?: number) {
    const query = candidateId ? `?candidateId=${candidateId}` : "";
    router.push(`/chat/${jobId}${query}`);
  }

  if (isLoading) {
    return <LoadingSpinner label="Loading results..." />;
  }

  if (error) {
    return (
      <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>
    );
  }

  if (!data) return null;

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold text-gray-900">{data.job_title}</h1>
          <p className="mt-1 text-sm text-gray-500">
            Showing Top {data.candidates.length} Candidates out of {data.total_candidates}
          </p>
        </div>
        {data.candidates.length > 0 && (
          <button
            type="button"
            onClick={() => goToChat()}
            className="rounded-lg border border-indigo-200 bg-indigo-50 px-4 py-2 text-sm font-medium text-indigo-700 hover:bg-indigo-100"
          >
            Ask AI to Compare Candidates
          </button>
        )}
      </div>

      {data.candidates.length === 0 ? (
        <EmptyState
          title="No candidates ranked yet"
          description="Upload CVs and analyze this job to see ranked candidates here."
        />
      ) : (
        <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
          {data.candidates.map((candidate) => (
            <CandidateCard
              key={candidate.candidate_id}
              candidate={candidate}
              onViewDetails={() => setSelectedCandidate(candidate)}
              onAskAI={() => goToChat(candidate.candidate_id)}
            />
          ))}
        </div>
      )}

      <CandidateDetailsModal
        candidate={selectedCandidate}
        onClose={() => setSelectedCandidate(null)}
        onAskAI={() => {
          if (selectedCandidate) goToChat(selectedCandidate.candidate_id);
        }}
      />
    </div>
  );
}

export default function Page() {
  return (
    <RequireRole role="hr">
      <ResultsPage />
    </RequireRole>
  );
}
