"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import RequireRole from "@/components/RequireRole";
import JobForm, { EMPTY_JOB_FORM_VALUE, type JobFormValue } from "@/components/JobForm";
import LoadingSpinner from "@/components/LoadingSpinner";
import { ApiError, createJob, generateJobPosting } from "@/services/api";

function CreateJobPage() {
  const router = useRouter();

  const [aiPrompt, setAiPrompt] = useState("");
  const [isGenerating, setIsGenerating] = useState(false);
  const [generateError, setGenerateError] = useState<string | null>(null);
  const [hasGeneratedDraft, setHasGeneratedDraft] = useState(false);

  const [form, setForm] = useState<JobFormValue>(EMPTY_JOB_FORM_VALUE);
  const [isSaving, setIsSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [titleError, setTitleError] = useState<string | null>(null);

  async function handleGenerate() {
    if (!aiPrompt.trim()) {
      setGenerateError("Describe the role you're hiring for first.");
      return;
    }
    setGenerateError(null);
    setIsGenerating(true);
    try {
      const draft = await generateJobPosting({ prompt: aiPrompt });
      setForm({
        title: draft.title,
        description: draft.description,
        responsibilities: draft.responsibilities,
        required_skills: draft.required_skills,
        preferred_skills: draft.preferred_skills,
        required_experience: draft.required_experience,
        education_requirement: draft.education_requirement,
        location: "",
        work_type: "",
        screening_questions: draft.screening_questions,
      });
      setHasGeneratedDraft(true);
    } catch (err) {
      setGenerateError(
        err instanceof ApiError || err instanceof Error ? err.message : "Failed to generate a job draft."
      );
    } finally {
      setIsGenerating(false);
    }
  }

  async function handleCreate() {
    if (!form.title.trim() || !form.description.trim()) {
      setTitleError("Job title and description are required.");
      return;
    }
    setTitleError(null);
    setSaveError(null);
    setIsSaving(true);
    try {
      const created = await createJob({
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
      router.push(`/jobs/${created.job_id}`);
    } catch (err) {
      setSaveError(err instanceof ApiError || err instanceof Error ? err.message : "Failed to create job.");
      setIsSaving(false);
    }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-gray-900">Create Job Posting</h1>
        <p className="mt-1 text-sm text-gray-500">
          Fill in the details manually, or describe the role and let AI draft it for you.
        </p>
      </div>

      <div className="rounded-xl border border-indigo-200 bg-indigo-50 p-5">
        <h2 className="text-sm font-semibold text-indigo-900">AI-Assisted Draft</h2>
        <p className="mt-1 text-sm text-indigo-700">
          Describe the role in a sentence or two. The AI will draft the fields below for you to review and edit
          &mdash; nothing is saved or published automatically.
        </p>
        <textarea
          value={aiPrompt}
          onChange={(e) => setAiPrompt(e.target.value)}
          disabled={isGenerating}
          rows={2}
          placeholder="e.g. I need a backend developer with 2+ years of experience using Python, FastAPI and PostgreSQL."
          className="mt-3 w-full rounded-lg border border-indigo-200 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500 disabled:bg-gray-50"
        />
        {generateError && <p className="mt-2 text-sm text-rose-600">{generateError}</p>}
        <button
          type="button"
          onClick={handleGenerate}
          disabled={isGenerating}
          className="mt-3 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
        >
          {isGenerating ? "Generating..." : "Generate Draft"}
        </button>
        {isGenerating && <LoadingSpinner label="Asking AI to draft the job posting..." />}
        {hasGeneratedDraft && !isGenerating && (
          <p className="mt-2 text-xs text-indigo-600">
            Draft generated below. Review and edit every field before creating the job &mdash; it will be saved as a
            draft, not published.
          </p>
        )}
      </div>

      <div className="space-y-6 rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
        <JobForm value={form} onChange={setForm} disabled={isSaving} />
        {titleError && <p className="text-sm text-rose-600">{titleError}</p>}
        {saveError && (
          <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
            {saveError}
          </div>
        )}
        <div className="flex justify-end gap-3">
          <button
            type="button"
            onClick={handleCreate}
            disabled={isSaving}
            className="rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
          >
            {isSaving ? "Saving..." : "Save as Draft"}
          </button>
        </div>
      </div>
    </div>
  );
}

export default function Page() {
  return (
    <RequireRole role="hr">
      <CreateJobPage />
    </RequireRole>
  );
}
