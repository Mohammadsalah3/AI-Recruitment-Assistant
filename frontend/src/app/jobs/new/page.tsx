"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import RequireRole from "@/components/RequireRole";
import JobForm, { EMPTY_JOB_FORM_VALUE, validateJobForm, type JobFormErrors, type JobFormValue } from "@/components/JobForm";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { Field, Textarea } from "@/components/ui/Field";
import { PageHeader } from "@/components/ui/PageHeader";
import { Panel } from "@/components/ui/Panel";
import { useCreateJob } from "@/hooks/queries";
import { errorMessage, generateJobPosting } from "@/services/api";

function CreateJobPage() {
  const router = useRouter();
  const createJob = useCreateJob();

  const [aiPrompt, setAiPrompt] = useState("");
  const [isGenerating, setIsGenerating] = useState(false);
  const [generateError, setGenerateError] = useState<string | null>(null);
  const [hasGeneratedDraft, setHasGeneratedDraft] = useState(false);

  const [form, setForm] = useState<JobFormValue>(EMPTY_JOB_FORM_VALUE);
  const [fieldErrors, setFieldErrors] = useState<JobFormErrors | null>(null);

  async function handleGenerate() {
    if (!aiPrompt.trim()) {
      setGenerateError("Describe the role first, for example the stack and seniority.");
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
      setGenerateError(errorMessage(err, "Couldn't write a draft. Try again or fill in the form yourself."));
    } finally {
      setIsGenerating(false);
    }
  }

  function handleCreate() {
    const errors = validateJobForm(form);
    setFieldErrors(errors);
    if (errors) return;
    createJob.mutate(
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
      { onSuccess: (created) => router.push(`/jobs/${created.job_id}`) }
    );
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <PageHeader
        title="Create job"
        description="Fill in the form, or describe the role and let AI write a first draft for you to edit."
        back={{ href: "/jobs", label: "Jobs" }}
      />

      <Panel title="Draft with AI" description="Nothing is saved or published until you choose to.">
        <Field label="Describe the role" hideLabel>
          {(control) => (
            <Textarea
              {...control}
              value={aiPrompt}
              onChange={(e) => setAiPrompt(e.target.value)}
              disabled={isGenerating}
              rows={2}
              placeholder="e.g. A backend developer with 2+ years of Python, FastAPI and PostgreSQL."
            />
          )}
        </Field>
        <div className="mt-3 flex flex-wrap items-center gap-3">
          <Button variant="secondary" onClick={handleGenerate} loading={isGenerating}>
            {isGenerating ? "Writing draft…" : "Write draft"}
          </Button>
          {hasGeneratedDraft && !isGenerating && (
            <p role="status" className="text-sm text-ink-muted">
              Draft filled in below. Review every field before saving.
            </p>
          )}
        </div>
        {generateError && (
          <Alert tone="error" className="mt-3">
            {generateError}
          </Alert>
        )}
      </Panel>

      <Panel title="Job details">
        <JobForm value={form} onChange={setForm} disabled={createJob.isPending} errors={fieldErrors ?? undefined} />
        {createJob.error && (
          <Alert tone="error" className="mt-5">
            {errorMessage(createJob.error, "Couldn't save the job.")}
          </Alert>
        )}
        <div className="mt-6 flex justify-end">
          <Button onClick={handleCreate} loading={createJob.isPending}>
            {createJob.isPending ? "Saving…" : "Save as draft"}
          </Button>
        </div>
      </Panel>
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
