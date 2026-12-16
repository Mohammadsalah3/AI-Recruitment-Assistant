"use client";

import { useState } from "react";
import { useParams, useRouter } from "next/navigation";
import RequireRole from "@/components/RequireRole";
import JobForm, { validateJobForm, type JobFormErrors, type JobFormValue } from "@/components/JobForm";
import JobStatusBadge from "@/components/JobStatusBadge";
import LoadingSpinner from "@/components/LoadingSpinner";
import { Alert } from "@/components/ui/Alert";
import { Button, ButtonLink } from "@/components/ui/Button";
import { PageHeader } from "@/components/ui/PageHeader";
import { Panel } from "@/components/ui/Panel";
import { useDeleteJob, useJob, useJobTransition, useUpdateJob } from "@/hooks/queries";
import { errorMessage } from "@/services/api";
import type { Job } from "@/types/job";

function jobToFormValue(job: Job): JobFormValue {
  return {
    title: job.title,
    description: job.description,
    responsibilities: job.responsibilities,
    required_skills: job.required_skills,
    preferred_skills: job.preferred_skills,
    required_experience: job.required_experience ?? "",
    education_requirement: job.education_requirement ?? "",
    location: job.location ?? "",
    work_type: job.work_type ?? "",
    screening_questions: job.screening_questions,
  };
}

const STATUS_HELP: Record<Job["status"], string> = {
  draft: "Only you can see this job. Publish it to let candidates apply.",
  published: "Candidates can see and apply to this job.",
  closed: "This job no longer accepts applications.",
};

function JobEditor({ job }: { job: Job }) {
  const router = useRouter();
  const updateJob = useUpdateJob(job.id);
  const transition = useJobTransition(job.id);
  const deleteJob = useDeleteJob(job.id);

  const [form, setForm] = useState<JobFormValue>(() => jobToFormValue(job));
  const [fieldErrors, setFieldErrors] = useState<JobFormErrors | null>(null);
  const [saved, setSaved] = useState(false);

  const busy = updateJob.isPending || transition.isPending || deleteJob.isPending;
  const actionError = transition.error ?? deleteJob.error;

  function handleSave() {
    const errors = validateJobForm(form);
    setFieldErrors(errors);
    setSaved(false);
    if (errors) return;
    updateJob.mutate(
      {
        title: form.title,
        description: form.description,
        responsibilities: form.responsibilities,
        required_skills: form.required_skills,
        preferred_skills: form.preferred_skills,
        required_experience: form.required_experience || null,
        education_requirement: form.education_requirement || null,
        location: form.location || null,
        work_type: form.work_type || null,
        screening_questions: form.screening_questions,
      },
      {
        onSuccess: (updated) => {
          setForm(jobToFormValue(updated));
          setSaved(true);
        },
      }
    );
  }

  function handleDelete() {
    if (!confirm(`Delete "${job.title}"? This can't be undone.`)) return;
    deleteJob.mutate(undefined, { onSuccess: () => router.push("/jobs") });
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <PageHeader
        back={{ href: "/jobs", label: "Jobs" }}
        title={
          <span className="flex flex-wrap items-center gap-3">
            {job.title}
            <JobStatusBadge status={job.status} />
          </span>
        }
        description={STATUS_HELP[job.status]}
        actions={<ButtonLink href={`/jobs/${job.id}/applications`}>Review applicants</ButtonLink>}
      />

      <Panel title="Visibility">
        <div className="flex flex-wrap items-center gap-2">
          {job.status === "draft" && (
            <Button onClick={() => transition.mutate("publish")} disabled={busy}>
              Publish
            </Button>
          )}
          {job.status === "published" && (
            <Button variant="secondary" onClick={() => transition.mutate("unpublish")} disabled={busy}>
              Move back to draft
            </Button>
          )}
          {job.status !== "closed" && (
            <Button variant="secondary" onClick={() => transition.mutate("close")} disabled={busy}>
              Close to new applications
            </Button>
          )}
          <Button
            variant="danger"
            onClick={handleDelete}
            disabled={busy || job.status === "published"}
            aria-describedby={job.status === "published" ? "delete-help" : undefined}
            className="sm:ml-auto"
          >
            Delete job
          </Button>
        </div>
        {job.status === "published" && (
          <p id="delete-help" className="mt-2 text-xs text-ink-subtle">
            Move a published job back to draft before deleting it.
          </p>
        )}
        {actionError && (
          <Alert tone="error" className="mt-3">
            {errorMessage(actionError)}
          </Alert>
        )}
      </Panel>

      <Panel title="Job details">
        <JobForm value={form} onChange={setForm} disabled={busy} errors={fieldErrors ?? undefined} />
        {updateJob.error && (
          <Alert tone="error" className="mt-5">
            {errorMessage(updateJob.error, "Couldn't save your changes.")}
          </Alert>
        )}
        <div className="mt-6 flex items-center justify-end gap-3">
          {saved && !updateJob.isPending && (
            <p role="status" className="text-sm text-primary">
              Changes saved.
            </p>
          )}
          <Button onClick={handleSave} loading={updateJob.isPending}>
            {updateJob.isPending ? "Saving…" : "Save changes"}
          </Button>
        </div>
      </Panel>
    </div>
  );
}

function EditJobPage() {
  const params = useParams<{ jobId: string }>();
  const { data: job, error } = useJob(Number(params.jobId));

  if (error) {
    return (
      <div className="mx-auto max-w-3xl">
        <Alert tone="error">{errorMessage(error, "Couldn't load this job.")}</Alert>
      </div>
    );
  }
  if (!job) return <LoadingSpinner label="Loading job…" />;
  // Keyed by id so the form state resets if the route changes to another job.
  return <JobEditor key={job.id} job={job} />;
}

export default function Page() {
  return (
    <RequireRole role="hr">
      <EditJobPage />
    </RequireRole>
  );
}
