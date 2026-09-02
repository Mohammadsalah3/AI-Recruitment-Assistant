"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import RequireRole from "@/components/RequireRole";
import LoadingSpinner from "@/components/LoadingSpinner";
import ApplicationStatusBadge from "@/components/ApplicationStatusBadge";
import { ApiError, applyToJob, getJob, getMyApplications, getMyProfile } from "@/services/api";
import type { Job } from "@/types/job";
import type { Application } from "@/types/application";

function ListSection({ title, items }: { title: string; items: string[] }) {
  if (items.length === 0) return null;
  return (
    <div>
      <h2 className="text-sm font-semibold text-gray-900">{title}</h2>
      <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-gray-600">
        {items.map((item, idx) => (
          <li key={idx}>{item}</li>
        ))}
      </ul>
    </div>
  );
}

function CandidateJobDetail() {
  const params = useParams<{ jobId: string }>();
  const jobId = Number(params.jobId);

  const [job, setJob] = useState<Job | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [existingApplication, setExistingApplication] = useState<Application | null>(null);
  const [hasResume, setHasResume] = useState<boolean | null>(null);
  const [isApplying, setIsApplying] = useState(false);
  const [applyError, setApplyError] = useState<string | null>(null);

  useEffect(() => {
    getJob(jobId)
      .then(setJob)
      .catch((err) => setError(err instanceof ApiError || err instanceof Error ? err.message : "Failed to load job."));

    getMyApplications()
      .then((applications) => {
        const match = applications.find((a) => a.job_id === jobId);
        if (match) setExistingApplication(match);
      })
      .catch(() => {
        // Non-fatal: the apply button will simply be shown, and a duplicate attempt is
        // rejected server-side.
      });

    getMyProfile()
      .then(() => setHasResume(true))
      .catch((err) => {
        if (err instanceof ApiError && err.status === 404) {
          setHasResume(false);
          return;
        }
        setHasResume(true);
      });
  }, [jobId]);

  async function handleApply() {
    setApplyError(null);
    setIsApplying(true);
    try {
      const application = await applyToJob(jobId);
      setExistingApplication(application);
    } catch (err) {
      setApplyError(err instanceof ApiError || err instanceof Error ? err.message : "Failed to submit application.");
    } finally {
      setIsApplying(false);
    }
  }

  if (error) {
    return (
      <div className="mx-auto max-w-3xl">
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>
        <Link href="/candidate" className="mt-4 inline-block text-sm text-indigo-600 hover:underline">
          &larr; Back to jobs
        </Link>
      </div>
    );
  }

  if (!job) {
    return <LoadingSpinner label="Loading job..." />;
  }

  return (
    <div className="mx-auto max-w-3xl">
      <Link href="/candidate" className="text-sm text-indigo-600 hover:underline">
        &larr; Back to jobs
      </Link>

      <div className="mt-4 rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h1 className="text-2xl font-semibold text-gray-900">{job.title}</h1>
            <div className="mt-1 flex flex-wrap gap-x-3 text-sm text-gray-500">
              {job.location && <span>{job.location}</span>}
              {job.work_type && <span className="capitalize">{job.work_type}</span>}
              {job.required_experience && <span>{job.required_experience}</span>}
            </div>
          </div>

          <div className="text-right">
            {existingApplication ? (
              <div className="flex items-center gap-2">
                <span className="text-sm text-gray-500">You&apos;ve applied</span>
                <ApplicationStatusBadge status={existingApplication.status} />
              </div>
            ) : hasResume === false ? (
              <Link
                href="/candidate/profile"
                className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
              >
                Upload resume to apply
              </Link>
            ) : (
              <button
                type="button"
                onClick={handleApply}
                disabled={isApplying || hasResume === null}
                className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
              >
                {isApplying ? "Applying..." : "Apply"}
              </button>
            )}
          </div>
        </div>
        {applyError && <p className="mt-2 text-sm text-rose-600">{applyError}</p>}

        <p className="mt-4 whitespace-pre-line text-sm text-gray-700">{job.description}</p>

        <div className="mt-6 space-y-4">
          <ListSection title="Responsibilities" items={job.responsibilities} />
          <ListSection title="Required Skills" items={job.required_skills} />
          <ListSection title="Preferred Skills" items={job.preferred_skills} />
          {job.education_requirement && (
            <div>
              <h2 className="text-sm font-semibold text-gray-900">Education</h2>
              <p className="mt-2 text-sm text-gray-600">{job.education_requirement}</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export default function Page() {
  return (
    <RequireRole role="candidate">
      <CandidateJobDetail />
    </RequireRole>
  );
}
