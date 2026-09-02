"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import RequireRole from "@/components/RequireRole";
import JobForm, { EMPTY_JOB_FORM_VALUE, type JobFormValue } from "@/components/JobForm";
import JobStatusBadge from "@/components/JobStatusBadge";
import LoadingSpinner from "@/components/LoadingSpinner";
import {
  ApiError,
  closeJob,
  deleteJob,
  getJob,
  publishJob,
  unpublishJob,
  updateJob,
} from "@/services/api";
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

function EditJobPage() {
  const router = useRouter();
  const params = useParams<{ jobId: string }>();
  const jobId = Number(params.jobId);

  const [job, setJob] = useState<Job | null>(null);
  const [form, setForm] = useState<JobFormValue>(EMPTY_JOB_FORM_VALUE);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [isSaving, setIsSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [saveMessage, setSaveMessage] = useState<string | null>(null);

  const [isTransitioning, setIsTransitioning] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  useEffect(() => {
    getJob(jobId)
      .then((data) => {
        setJob(data);
        setForm(jobToFormValue(data));
      })
      .catch((err) => setLoadError(err instanceof ApiError || err instanceof Error ? err.message : "Failed to load job."));
  }, [jobId]);

  async function handleSave() {
    if (!form.title.trim() || !form.description.trim()) {
      setSaveError("Job title and description are required.");
      return;
    }
    setSaveError(null);
    setSaveMessage(null);
    setIsSaving(true);
    try {
      const updated = await updateJob(jobId, {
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
      });
      setJob(updated);
      setForm(jobToFormValue(updated));
      setSaveMessage("Changes saved.");
    } catch (err) {
      setSaveError(err instanceof ApiError || err instanceof Error ? err.message : "Failed to save changes.");
    } finally {
      setIsSaving(false);
    }
  }

  async function runAction(action: () => Promise<Job>) {
    setActionError(null);
    setIsTransitioning(true);
    try {
      const updated = await action();
      setJob(updated);
      setForm(jobToFormValue(updated));
    } catch (err) {
      setActionError(err instanceof ApiError || err instanceof Error ? err.message : "Action failed.");
    } finally {
      setIsTransitioning(false);
    }
  }

  async function handleDelete() {
    if (!confirm("Delete this job posting? This cannot be undone.")) return;
    setActionError(null);
    setIsTransitioning(true);
    try {
      await deleteJob(jobId);
      router.push("/jobs");
    } catch (err) {
      setActionError(err instanceof ApiError || err instanceof Error ? err.message : "Failed to delete job.");
      setIsTransitioning(false);
    }
  }

  if (loadError) {
    return (
      <div className="mx-auto max-w-3xl rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
        {loadError}
      </div>
    );
  }

  if (!job) {
    return <LoadingSpinner label="Loading job..." />;
  }

  const busy = isSaving || isTransitioning;

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-semibold text-gray-900">{job.title}</h1>
            <JobStatusBadge status={job.status} />
          </div>
          <p className="mt-1 text-sm text-gray-500">
            Created {new Date(job.created_at).toLocaleDateString()}
            {job.updated_at && ` · Updated ${new Date(job.updated_at).toLocaleDateString()}`}
          </p>
        </div>
      </div>

      <div className="flex flex-wrap gap-2 rounded-xl border border-gray-200 bg-white p-4 shadow-sm">
        <Link
          href={`/jobs/${jobId}/applications`}
          className="rounded-lg border border-gray-300 px-4 py-2 text-sm font-semibold text-gray-700 hover:bg-gray-50"
        >
          View Applications
        </Link>
        {job.status === "draft" && (
          <button
            type="button"
            onClick={() => runAction(() => publishJob(jobId))}
            disabled={busy}
            className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-700 disabled:opacity-60"
          >
            Publish
          </button>
        )}
        {job.status === "published" && (
          <button
            type="button"
            onClick={() => runAction(() => unpublishJob(jobId))}
            disabled={busy}
            className="rounded-lg border border-gray-300 px-4 py-2 text-sm font-semibold text-gray-700 hover:bg-gray-50 disabled:opacity-60"
          >
            Unpublish (back to draft)
          </button>
        )}
        {job.status !== "closed" && (
          <button
            type="button"
            onClick={() => runAction(() => closeJob(jobId))}
            disabled={busy}
            className="rounded-lg border border-gray-300 px-4 py-2 text-sm font-semibold text-gray-700 hover:bg-gray-50 disabled:opacity-60"
          >
            Close
          </button>
        )}
        <button
          type="button"
          onClick={handleDelete}
          disabled={busy || job.status === "published"}
          title={job.status === "published" ? "Unpublish before deleting" : undefined}
          className="ml-auto rounded-lg border border-rose-200 px-4 py-2 text-sm font-semibold text-rose-600 hover:bg-rose-50 disabled:opacity-40"
        >
          Delete
        </button>
      </div>
      {actionError && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {actionError}
        </div>
      )}

      <div className="space-y-6 rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
        <JobForm value={form} onChange={setForm} disabled={busy} />
        {saveError && <p className="text-sm text-rose-600">{saveError}</p>}
        {saveMessage && <p className="text-sm text-emerald-600">{saveMessage}</p>}
        <div className="flex justify-end">
          <button
            type="button"
            onClick={handleSave}
            disabled={busy}
            className="rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
          >
            {isSaving ? "Saving..." : "Save Changes"}
          </button>
        </div>
      </div>
    </div>
  );
}

export default function Page() {
  return (
    <RequireRole role="hr">
      <EditJobPage />
    </RequireRole>
  );
}
