"use client";

import Link from "next/link";
import RequireRole from "@/components/RequireRole";
import LoadingSpinner from "@/components/LoadingSpinner";
import EmptyState from "@/components/EmptyState";
import ApplicationStatusBadge from "@/components/ApplicationStatusBadge";
import { Alert } from "@/components/ui/Alert";
import { ButtonLink } from "@/components/ui/Button";
import { PageHeader } from "@/components/ui/PageHeader";
import { useMyApplications } from "@/hooks/queries";
import { errorMessage } from "@/services/api";

function MyApplicationsPage() {
  const { data: applications, error, isPending } = useMyApplications();

  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader title="My applications" description="Where each of your applications stands." />

      {error && <Alert tone="error">{errorMessage(error, "Couldn't load your applications.")}</Alert>}
      {isPending && <LoadingSpinner label="Loading applications…" />}

      {applications && applications.length === 0 && (
        <EmptyState
          title="You haven't applied yet"
          description="Find a role that fits and apply with your CV."
          action={<ButtonLink href="/candidate">Browse open roles</ButtonLink>}
        />
      )}

      {applications && applications.length > 0 && (
        <ul className="divide-y divide-line overflow-hidden rounded-panel border border-line bg-surface">
          {applications.map((application) => (
            <li key={application.id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-4">
              <div className="min-w-0">
                <Link href={`/candidate/jobs/${application.job_id}`} className="font-semibold text-ink hover:text-primary hover:underline">
                  {application.job_title}
                </Link>
                <p className="mt-0.5 text-xs text-ink-subtle">
                  Applied <time dateTime={application.created_at}>{new Date(application.created_at).toLocaleDateString()}</time>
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
