"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import RequireRole from "@/components/RequireRole";
import JobStatusBadge from "@/components/JobStatusBadge";
import LoadingSpinner from "@/components/LoadingSpinner";
import { ApiError, listJobs } from "@/services/api";
import type { Job } from "@/types/job";

function JobsDashboard() {
  const [jobs, setJobs] = useState<Job[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    listJobs()
      .then(setJobs)
      .catch((err) => setError(err instanceof ApiError || err instanceof Error ? err.message : "Failed to load jobs."));
  }, []);

  return (
    <div className="mx-auto max-w-4xl">
      <div className="mb-8 flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold text-gray-900">Your Job Postings</h1>
          <p className="mt-1 text-sm text-gray-500">Create, edit, and publish job postings.</p>
        </div>
        <Link
          href="/jobs/new"
          className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
        >
          + Create Job
        </Link>
      </div>

      {error && (
        <div className="mb-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {!jobs && !error && <LoadingSpinner label="Loading jobs..." />}

      {jobs && jobs.length === 0 && (
        <div className="rounded-xl border border-dashed border-gray-300 bg-white p-10 text-center text-sm text-gray-500">
          You haven&apos;t created any job postings yet.
        </div>
      )}

      {jobs && jobs.length > 0 && (
        <ul className="space-y-3">
          {jobs.map((job) => (
            <li key={job.id}>
              <Link
                href={`/jobs/${job.id}`}
                className="flex items-center justify-between rounded-xl border border-gray-200 bg-white p-4 shadow-sm hover:border-indigo-300"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-medium text-gray-900">{job.title}</span>
                    <JobStatusBadge status={job.status} />
                  </div>
                  <p className="mt-1 line-clamp-1 text-sm text-gray-500">{job.description}</p>
                </div>
                <span className="shrink-0 text-xs text-gray-400">
                  {new Date(job.created_at).toLocaleDateString()}
                </span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export default function Page() {
  return (
    <RequireRole role="hr">
      <JobsDashboard />
    </RequireRole>
  );
}
