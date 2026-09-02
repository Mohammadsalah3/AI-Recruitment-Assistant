"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import RequireRole from "@/components/RequireRole";
import LoadingSpinner from "@/components/LoadingSpinner";
import { useAuth } from "@/context/AuthContext";
import { ApiError, listJobs } from "@/services/api";
import type { Job } from "@/types/job";

function CandidateDashboard() {
  const { user } = useAuth();
  const [jobs, setJobs] = useState<Job[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    listJobs()
      .then(setJobs)
      .catch((err) => setError(err instanceof ApiError || err instanceof Error ? err.message : "Failed to load jobs."));
  }, []);

  return (
    <div className="mx-auto max-w-3xl">
      <div className="mb-8">
        <h1 className="text-2xl font-semibold text-gray-900">Welcome, {user?.full_name}</h1>
        <p className="mt-1 text-sm text-gray-500">Browse open roles below.</p>
      </div>

      {error && (
        <div className="mb-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {!jobs && !error && <LoadingSpinner label="Loading jobs..." />}

      {jobs && jobs.length === 0 && (
        <div className="rounded-xl border border-dashed border-gray-300 bg-white p-10 text-center text-sm text-gray-500">
          No open roles right now. Check back soon.
        </div>
      )}

      {jobs && jobs.length > 0 && (
        <ul className="space-y-3">
          {jobs.map((job) => (
            <li key={job.id}>
              <Link
                href={`/candidate/jobs/${job.id}`}
                className="block rounded-xl border border-gray-200 bg-white p-4 shadow-sm hover:border-indigo-300"
              >
                <div className="font-medium text-gray-900">{job.title}</div>
                <div className="mt-1 flex flex-wrap gap-x-3 text-xs text-gray-500">
                  {job.location && <span>{job.location}</span>}
                  {job.work_type && <span className="capitalize">{job.work_type}</span>}
                  {job.required_experience && <span>{job.required_experience}</span>}
                </div>
                <p className="mt-2 line-clamp-2 text-sm text-gray-500">{job.description}</p>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export default function CandidatePage() {
  return (
    <RequireRole role="candidate">
      <CandidateDashboard />
    </RequireRole>
  );
}
