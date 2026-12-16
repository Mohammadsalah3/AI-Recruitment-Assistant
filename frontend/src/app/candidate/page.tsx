"use client";

import Link from "next/link";
import RequireRole from "@/components/RequireRole";
import LoadingSpinner from "@/components/LoadingSpinner";
import EmptyState from "@/components/EmptyState";
import { Alert } from "@/components/ui/Alert";
import { PageHeader } from "@/components/ui/PageHeader";
import { useAuth } from "@/context/AuthContext";
import { useJobs } from "@/hooks/queries";
import { errorMessage } from "@/services/api";
import { jobFacts } from "@/lib/jobFacts";

function CandidateDashboard() {
  const { user } = useAuth();
  const { data: jobs, error, isPending } = useJobs();
  const firstName = user?.full_name.split(" ")[0];

  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader title="Open roles" description={firstName ? `Welcome back, ${firstName}. Pick a role to read more and apply.` : undefined} />

      {error && <Alert tone="error">{errorMessage(error, "Couldn't load open roles.")}</Alert>}
      {isPending && <LoadingSpinner label="Loading open roles…" />}

      {jobs && jobs.length === 0 && (
        <EmptyState title="No open roles right now" description="New roles appear here as soon as they're published." />
      )}

      {jobs && jobs.length > 0 && (
        <ul className="divide-y divide-line overflow-hidden rounded-panel border border-line bg-surface">
          {jobs.map((job) => (
            <li key={job.id}>
              <Link href={`/candidate/jobs/${job.id}`} className="block px-5 py-4 hover:bg-sunken/60">
                <p className="font-semibold text-ink">{job.title}</p>
                {jobFacts(job).length > 0 && (
                  <ul className="mt-1 flex flex-wrap gap-x-4 gap-y-0.5 text-sm text-ink-muted">
                    {jobFacts(job).map((fact) => (
                      <li key={fact}>{fact}</li>
                    ))}
                  </ul>
                )}
                <p className="mt-2 line-clamp-2 max-w-prose text-sm text-ink-muted">{job.description}</p>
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
