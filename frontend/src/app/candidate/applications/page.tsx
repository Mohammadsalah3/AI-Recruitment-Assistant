"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import RequireRole from "@/components/RequireRole";
import LoadingSpinner from "@/components/LoadingSpinner";
import EmptyState from "@/components/EmptyState";
import ApplicationStatusBadge from "@/components/ApplicationStatusBadge";
import { ApiError, getMyApplications } from "@/services/api";
import type { Application } from "@/types/application";

function MyApplicationsPage() {
  const [applications, setApplications] = useState<Application[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getMyApplications()
      .then(setApplications)
      .catch((err) => setError(err instanceof ApiError || err instanceof Error ? err.message : "Failed to load applications."));
  }, []);

  return (
    <div className="mx-auto max-w-3xl">
      <div className="mb-8">
        <h1 className="text-2xl font-semibold text-gray-900">My Applications</h1>
        <p className="mt-1 text-sm text-gray-500">Track the status of the jobs you&apos;ve applied to.</p>
      </div>

      {error && (
        <div className="mb-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>
      )}

      {!applications && !error && <LoadingSpinner label="Loading applications..." />}

      {applications && applications.length === 0 && (
        <EmptyState
          title="No applications yet"
          description="Browse open roles and apply to see them listed here."
        />
      )}

      {applications && applications.length > 0 && (
        <ul className="space-y-3">
          {applications.map((application) => (
            <li
              key={application.id}
              className="flex items-center justify-between rounded-xl border border-gray-200 bg-white p-4 shadow-sm"
            >
              <div>
                <Link href={`/candidate/jobs/${application.job_id}`} className="font-medium text-gray-900 hover:text-indigo-600">
                  {application.job_title}
                </Link>
                <p className="mt-1 text-xs text-gray-500">
                  Applied {new Date(application.created_at).toLocaleDateString()}
                </p>
              </div>
              <ApplicationStatusBadge status={application.status} />
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export default function Page() {
  return (
    <RequireRole role="candidate">
      <MyApplicationsPage />
    </RequireRole>
  );
}
