"use client";

import Link from "next/link";
import RequireRole from "@/components/RequireRole";
import JobStatusBadge from "@/components/JobStatusBadge";
import LoadingSpinner from "@/components/LoadingSpinner";
import EmptyState from "@/components/EmptyState";
import { Alert } from "@/components/ui/Alert";
import { ButtonLink } from "@/components/ui/Button";
import { PageHeader } from "@/components/ui/PageHeader";
import { useJobs } from "@/hooks/queries";
import { errorMessage } from "@/services/api";

function JobsDashboard() {
  const { data: jobs, error, isPending } = useJobs();

  return (
    <div className="mx-auto max-w-4xl">
      <PageHeader
        title="Jobs"
        description="Your job postings. Open one to edit it, publish it, or review its applicants."
        actions={<ButtonLink href="/jobs/new">Create job</ButtonLink>}
      />

      {error && <Alert tone="error">{errorMessage(error, "Couldn't load your jobs.")}</Alert>}
      {isPending && <LoadingSpinner label="Loading jobs…" />}

      {jobs && jobs.length === 0 && (
        <EmptyState
          title="No jobs yet"
          description="Create a job to start collecting applications, or use Quick match to rank a stack of CVs right away."
          action={<ButtonLink href="/jobs/new">Create job</ButtonLink>}
        />
      )}

      {jobs && jobs.length > 0 && (
        <ul className="divide-y divide-line overflow-hidden rounded-panel border border-line bg-surface">
          {jobs.map((job) => (
            <li key={job.id}>
              <Link
                href={`/jobs/${job.id}`}
                className="flex items-start justify-between gap-4 px-5 py-4 hover:bg-sunken/60 focus-visible:bg-sunken/60"
              >
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-semibold text-ink">{job.title}</span>
                    <JobStatusBadge status={job.status} />
                  </div>
                  <p className="mt-1 line-clamp-1 text-sm text-ink-muted">{job.description}</p>
                </div>
                <time dateTime={job.created_at} className="shrink-0 text-xs text-ink-subtle">
                  {new Date(job.created_at).toLocaleDateString()}
                </time>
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
