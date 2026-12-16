"use client";

import { useState } from "react";
import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import RequireRole from "@/components/RequireRole";
import LoadingSpinner from "@/components/LoadingSpinner";
import EmptyState from "@/components/EmptyState";
import ApplicationStatusSelect from "@/components/ApplicationStatusSelect";
import ScreeningProgress from "@/components/ScreeningProgress";
import ScreeningResultCard from "@/components/ScreeningResultCard";
import { Alert } from "@/components/ui/Alert";
import { Button, buttonClasses } from "@/components/ui/Button";
import { Field, Input } from "@/components/ui/Field";
import { PageHeader } from "@/components/ui/PageHeader";
import { Panel } from "@/components/ui/Panel";
import {
  useJob,
  useJobApplications,
  useLatestScreeningRun,
  useRunScreening,
  useUpdateApplicationStatus,
} from "@/hooks/queries";
import { downloadApplicationResume, errorMessage } from "@/services/api";
import type { ApplicationStatus } from "@/types/application";
import { isScreeningRunActive } from "@/types/screening";

function JobApplicationsPage() {
  const params = useParams<{ jobId: string }>();
  const searchParams = useSearchParams();
  const jobId = Number(params.jobId);
  const screeningNotStarted = searchParams.get("screening") === "not-started";

  const { data: job } = useJob(jobId);
  const applicationsQuery = useJobApplications(jobId);
  const runQuery = useLatestScreeningRun(jobId);
  const runScreening = useRunScreening(jobId);
  const updateStatus = useUpdateApplicationStatus(jobId);

  const applications = applicationsQuery.data;
  const run = runQuery.data ?? null;
  const applicantCount = applications?.length ?? 0;
  const runActive = run !== null && isScreeningRunActive(run);

  const [topKInput, setTopKInput] = useState<number | null>(null);
  const topK = Math.max(1, Math.min(applicantCount || 1, topKInput ?? 10));
  const [downloadingId, setDownloadingId] = useState<number | null>(null);
  const [rowError, setRowError] = useState<string | null>(null);

  const statusById = new Map(applications?.map((a) => [a.id, a.status]));

  function changeStatus(applicationId: number, status: ApplicationStatus) {
    setRowError(null);
    updateStatus.mutate(
      { applicationId, status },
      { onError: (err) => setRowError(errorMessage(err, "Couldn't update the status.")) }
    );
  }

  async function handleDownload(applicationId: number) {
    setRowError(null);
    setDownloadingId(applicationId);
    try {
      await downloadApplicationResume(applicationId);
    } catch (err) {
      setRowError(errorMessage(err, "Couldn't open the CV."));
    } finally {
      setDownloadingId(null);
    }
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <PageHeader
        back={{ href: `/jobs/${jobId}`, label: job ? job.title : "Job" }}
        title="Applicants"
        description={
          applications
            ? `${applicantCount} ${applicantCount === 1 ? "person has" : "people have"} applied${job ? ` to ${job.title}` : ""}.`
            : undefined
        }
      />

      {screeningNotStarted && !run && (
        <Alert tone="warning" title="Screening didn't start">
          Your CVs were imported, but screening couldn&apos;t be started. Start it below.
        </Alert>
      )}
      {applicationsQuery.error && (
        <Alert tone="error">{errorMessage(applicationsQuery.error, "Couldn't load applicants.")}</Alert>
      )}
      {rowError && <Alert tone="error">{rowError}</Alert>}
      {applicationsQuery.isPending && <LoadingSpinner label="Loading applicants…" />}

      {applications && applications.length === 0 && (
        <EmptyState
          title="No applicants yet"
          description="Applicants appear here once candidates apply to the published job, or when you import CVs with Quick match."
        />
      )}

      {applications && applications.length > 0 && (
        <>
          <Panel
            title="AI screening"
            description="Ranks every applicant by role fit, skills and experience, then writes up the top candidates."
          >
            {runActive && run ? (
              <ScreeningProgress run={run} />
            ) : (
              <form
                className="flex flex-wrap items-end gap-3"
                onSubmit={(e) => {
                  e.preventDefault();
                  runScreening.mutate(topK);
                }}
              >
                <Field label="Write up the top" className="w-32">
                  {(control) => (
                    <Input
                      {...control}
                      type="number"
                      min={1}
                      max={applicantCount}
                      value={topK}
                      onChange={(e) => setTopKInput(Number(e.target.value) || 1)}
                      className="tabular-nums"
                    />
                  )}
                </Field>
                <Button type="submit" loading={runScreening.isPending}>
                  {run ? "Run screening again" : "Run screening"}
                </Button>
                {run?.status === "completed" && (
                  <p className="text-xs text-ink-subtle sm:ml-auto">
                    Last run {new Date(run.created_at).toLocaleString()}
                  </p>
                )}
              </form>
            )}
            {runScreening.error && (
              <Alert tone="error" className="mt-3">
                {errorMessage(runScreening.error, "Couldn't start screening.")}
              </Alert>
            )}
            {run?.status === "failed" && (
              <Alert tone="error" className="mt-3" title="The last screening run failed">
                {run.error_message ?? "Something went wrong."} Run it again to retry.
              </Alert>
            )}
          </Panel>

          {run?.status === "completed" && run.results.length > 0 && (
            <Panel
              flush
              title={`Shortlist: top ${run.results.length} of ${run.applicant_count}`}
              description="Ranked by overall match. The bar shows how role fit, skills and experience add up to it."
              actions={
                <Link href={`/chat/${jobId}`} className={buttonClasses("secondary", "sm")}>
                  Ask about the shortlist
                </Link>
              }
            >
              <ul className="divide-y divide-line">
                {run.results.map((result) => (
                  <ScreeningResultCard
                    key={result.id}
                    jobId={jobId}
                    result={result}
                    weights={run.scoring_weights}
                    status={statusById.get(result.application_id)}
                    onStatusChange={(status) => changeStatus(result.application_id, status)}
                    statusUpdating={updateStatus.isPending && updateStatus.variables?.applicationId === result.application_id}
                    onDownloadResume={() => handleDownload(result.application_id)}
                    downloading={downloadingId === result.application_id}
                  />
                ))}
              </ul>
            </Panel>
          )}

          <Panel flush title="All applicants">
            <ul className="divide-y divide-line">
              {applications.map((application) => (
                <li key={application.id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-3">
                  <div className="min-w-0">
                    <p className="font-medium text-ink">{application.candidate_name}</p>
                    <p className="text-xs text-ink-subtle">
                      {application.candidate_email ? `${application.candidate_email}, ` : ""}applied{" "}
                      {new Date(application.created_at).toLocaleDateString()}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <ApplicationStatusSelect
                      value={application.status}
                      onChange={(status) => changeStatus(application.id, status)}
                      candidateName={application.candidate_name}
                      disabled={updateStatus.isPending && updateStatus.variables?.applicationId === application.id}
                    />
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => handleDownload(application.id)}
                      loading={downloadingId === application.id}
                    >
                      CV<span className="sr-only"> for {application.candidate_name}</span>
                    </Button>
                  </div>
                </li>
              ))}
            </ul>
          </Panel>
        </>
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
