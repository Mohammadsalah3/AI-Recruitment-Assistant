"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import RequireRole from "@/components/RequireRole";
import LoadingSpinner from "@/components/LoadingSpinner";
import EmptyState from "@/components/EmptyState";
import ApplicationStatusBadge from "@/components/ApplicationStatusBadge";
import ScreeningProgress from "@/components/ScreeningProgress";
import ScreeningResultCard from "@/components/ScreeningResultCard";
import {
  ApiError,
  downloadApplicationResume,
  getJob,
  getJobApplications,
  getLatestScreeningRun,
  getScreeningRun,
  runScreening,
  updateApplicationStatus,
} from "@/services/api";
import type { Job } from "@/types/job";
import type { ApplicationForHR, ApplicationStatus } from "@/types/application";
import { isScreeningRunActive, type ScreeningRun } from "@/types/screening";

const POLL_INTERVAL_MS = 2000;

const STATUS_OPTIONS: ApplicationStatus[] = ["applied", "screening", "shortlisted", "interview", "rejected"];

function JobApplicationsPage() {
  const params = useParams<{ jobId: string }>();
  const searchParams = useSearchParams();
  const jobId = Number(params.jobId);
  const screeningNotStarted = searchParams.get("screening") === "not-started";

  const [job, setJob] = useState<Job | null>(null);
  const [applications, setApplications] = useState<ApplicationForHR[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [updatingId, setUpdatingId] = useState<number | null>(null);
  const [downloadingId, setDownloadingId] = useState<number | null>(null);
  const [rowError, setRowError] = useState<string | null>(null);

  const [topK, setTopK] = useState(10);
  const [screeningRun, setScreeningRun] = useState<ScreeningRun | null>(null);
  // True only while the "queue a run" request itself is in flight; the run is then polled.
  const [screeningLoading, setScreeningLoading] = useState(false);
  const [screeningError, setScreeningError] = useState<string | null>(null);
  const [loadingPastRun, setLoadingPastRun] = useState(true);

  useEffect(() => {
    getJob(jobId).then(setJob).catch(() => undefined);
    getJobApplications(jobId)
      .then((apps) => {
        setApplications(apps);
        setTopK((prev) => Math.min(prev, Math.max(apps.length, 1)));
      })
      .catch((err) => setError(err instanceof ApiError || err instanceof Error ? err.message : "Failed to load applications."));
  }, [jobId]);

  useEffect(() => {
    getLatestScreeningRun(jobId)
      .then(setScreeningRun)
      .catch(() => undefined)
      .finally(() => setLoadingPastRun(false));
  }, [jobId]);

  // Poll a queued/running run (including one started before this page was opened) until it ends.
  const activeRunId = screeningRun && isScreeningRunActive(screeningRun) ? screeningRun.id : null;
  const activeRunProgress = screeningRun?.progress_done;
  const activeRunStatus = screeningRun?.status;
  useEffect(() => {
    if (activeRunId === null) return;
    const timer = window.setTimeout(() => {
      getScreeningRun(jobId, activeRunId)
        .then(setScreeningRun)
        .catch((err) =>
          setScreeningError(err instanceof ApiError || err instanceof Error ? err.message : "Lost track of the screening run.")
        );
    }, POLL_INTERVAL_MS);
    return () => window.clearTimeout(timer);
  }, [jobId, activeRunId, activeRunProgress, activeRunStatus]);

  async function handleStatusChange(applicationId: number, status: ApplicationStatus) {
    setRowError(null);
    setUpdatingId(applicationId);
    try {
      const updated = await updateApplicationStatus(applicationId, status);
      setApplications((prev) => prev?.map((a) => (a.id === applicationId ? updated : a)) ?? prev);
    } catch (err) {
      setRowError(err instanceof ApiError || err instanceof Error ? err.message : "Failed to update status.");
    } finally {
      setUpdatingId(null);
    }
  }

  async function handleDownload(applicationId: number) {
    setRowError(null);
    setDownloadingId(applicationId);
    try {
      await downloadApplicationResume(applicationId);
    } catch (err) {
      setRowError(err instanceof ApiError || err instanceof Error ? err.message : "Failed to download resume.");
    } finally {
      setDownloadingId(null);
    }
  }

  const handleRunScreening = useCallback(async () => {
    setScreeningError(null);
    setScreeningLoading(true);
    try {
      const run = await runScreening(jobId, { top_k: topK });
      setScreeningRun(run);
    } catch (err) {
      setScreeningError(err instanceof ApiError || err instanceof Error ? err.message : "Failed to run AI screening.");
    } finally {
      setScreeningLoading(false);
    }
  }, [jobId, topK]);

  const applicantCount = applications?.length ?? 0;

  return (
    <div className="mx-auto max-w-4xl">
      <Link href={`/jobs/${jobId}`} className="text-sm text-indigo-600 hover:underline">
        &larr; Back to job
      </Link>

      <div className="mt-4 mb-6">
        <h1 className="text-2xl font-semibold text-gray-900">Applications{job ? ` for ${job.title}` : ""}</h1>
        <p className="mt-1 text-sm text-gray-500">
          {applications ? `${applicantCount} applicant${applicantCount === 1 ? "" : "s"}` : "Candidates who have applied to this job."}
        </p>
      </div>

      {screeningNotStarted && !screeningRun && (
        <div className="mb-4 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800" role="status">
          Your CVs were imported, but AI screening couldn&apos;t be started. Use &ldquo;Run AI Screening&rdquo; below to start it.
        </div>
      )}
      {error && (
        <div className="mb-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>
      )}
      {rowError && (
        <div className="mb-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{rowError}</div>
      )}

      {!applications && !error && <LoadingSpinner label="Loading applications..." />}

      {applications && applications.length === 0 && (
        <EmptyState title="No applications yet" description="Applications will show up here once candidates apply." />
      )}

      {applications && applications.length > 0 && (
        <>
          <div className="mb-6 rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
            <div className="flex flex-wrap items-end justify-between gap-4">
              <div>
                <h2 className="font-semibold text-gray-900">Run AI Screening</h2>
                <p className="mt-1 text-sm text-gray-500">
                  Rank applicants by semantic fit, skill match, and experience, then generate hiring
                  insights and interview questions for the top candidates.
                </p>
              </div>
              <div className="flex items-end gap-3">
                <div>
                  <label htmlFor="top-k-input" className="mb-1 block text-xs font-medium text-gray-600">
                    Top K
                  </label>
                  <input
                    id="top-k-input"
                    type="number"
                    min={1}
                    max={applicantCount}
                    value={topK}
                    onChange={(e) => setTopK(Math.max(1, Math.min(applicantCount, Number(e.target.value) || 1)))}
                    className="w-24 rounded-lg border border-gray-300 px-3 py-2 text-sm text-gray-900 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
                  />
                </div>
                <button
                  type="button"
                  onClick={handleRunScreening}
                  disabled={screeningLoading || applicantCount === 0 || activeRunId !== null}
                  className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60"
                >
                  {screeningLoading ? "Starting..." : activeRunId !== null ? "Screening in progress" : "Run AI Screening"}
                </button>
              </div>
            </div>
            {screeningError && <p className="mt-3 text-sm text-rose-700">{screeningError}</p>}
          </div>

          <ul className="mb-8 space-y-3">
            {applications.map((application) => (
              <li
                key={application.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-gray-200 bg-white p-4 shadow-sm"
              >
                <div>
                  <div className="font-medium text-gray-900">{application.candidate_name}</div>
                  {application.candidate_email && <div className="text-xs text-gray-500">{application.candidate_email}</div>}
                  <div className="mt-1 text-xs text-gray-400">
                    Applied {new Date(application.created_at).toLocaleDateString()}
                  </div>
                </div>

                <div className="flex items-center gap-3">
                  <ApplicationStatusBadge status={application.status} />
                  <select
                    value={application.status}
                    disabled={updatingId === application.id}
                    onChange={(e) => handleStatusChange(application.id, e.target.value as ApplicationStatus)}
                    className="rounded-lg border border-gray-300 px-2 py-1.5 text-sm text-gray-700 disabled:opacity-60"
                  >
                    {STATUS_OPTIONS.map((status) => (
                      <option key={status} value={status}>
                        {status}
                      </option>
                    ))}
                  </select>
                  <button
                    type="button"
                    onClick={() => handleDownload(application.id)}
                    disabled={downloadingId === application.id}
                    className="rounded-lg border border-gray-300 px-3 py-1.5 text-sm font-medium text-gray-600 hover:bg-gray-50 disabled:opacity-60"
                  >
                    {downloadingId === application.id ? "Downloading..." : "CV"}
                  </button>
                </div>
              </li>
            ))}
          </ul>
        </>
      )}

      {loadingPastRun && applications && applications.length > 0 && (
        <LoadingSpinner label="Checking for previous screening results..." />
      )}

      {screeningRun && isScreeningRunActive(screeningRun) && <ScreeningProgress run={screeningRun} />}

      {screeningRun?.status === "failed" && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700" role="alert">
          The last screening run failed: {screeningRun.error_message ?? "unknown error"}. You can run it again.
        </div>
      )}

      {screeningRun?.status === "completed" && (
        <div>
          <div className="mb-4 flex items-baseline justify-between">
            <h2 className="text-lg font-semibold text-gray-900">
              Screening Results (Top {screeningRun.results.length} of {screeningRun.applicant_count})
            </h2>
            <div className="flex items-center gap-4">
              <Link href={`/chat/${jobId}`} className="text-sm font-medium text-indigo-600 hover:underline">
                Ask AI about these candidates
              </Link>
              <span className="text-xs text-gray-400">
                Run on {new Date(screeningRun.created_at).toLocaleString()}
              </span>
            </div>
          </div>
          <div className="space-y-4">
            {screeningRun.results.map((result) => (
              <ScreeningResultCard
                key={result.id}
                jobId={jobId}
                result={result}
                onDownloadResume={() => handleDownload(result.application_id)}
                downloading={downloadingId === result.application_id}
              />
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

export default function Page() {
  return (
    <RequireRole role="hr">
      <JobApplicationsPage />
    </RequireRole>
  );
}
