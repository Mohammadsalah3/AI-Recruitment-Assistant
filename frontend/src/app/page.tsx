"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import RequireRole from "@/components/RequireRole";
import UploadForm from "@/components/UploadForm";
import TopKSelector from "@/components/TopKSelector";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { Field, Input, Textarea } from "@/components/ui/Field";
import { PageHeader } from "@/components/ui/PageHeader";
import { Panel } from "@/components/ui/Panel";
import { cx } from "@/lib/cx";
import { createJob, errorMessage, importApplications, runScreening } from "@/services/api";

type Step = "creating-job" | "importing-cvs" | "queueing";

const STEPS: Array<{ id: Step; label: string }> = [
  { id: "creating-job", label: "Save the job" },
  { id: "importing-cvs", label: "Read the CVs" },
  { id: "queueing", label: "Start screening" },
];

interface FormErrors {
  jobTitle?: string;
  jobDescription?: string;
  files?: string;
}

function StepList({ current }: { current: Step }) {
  const currentIndex = STEPS.findIndex((s) => s.id === current);
  return (
    <ol className="space-y-2" aria-label="Progress">
      {STEPS.map((step, index) => {
        const state = index < currentIndex ? "done" : index === currentIndex ? "current" : "todo";
        return (
          <li key={step.id} className="flex items-center gap-3 text-sm" aria-current={state === "current" ? "step" : undefined}>
            <span
              aria-hidden="true"
              className={cx(
                "flex h-6 w-6 items-center justify-center rounded-full text-xs font-semibold tabular-nums",
                state === "done" && "bg-primary text-white",
                state === "current" && "border-2 border-primary text-primary",
                state === "todo" && "border border-line-strong text-ink-subtle"
              )}
            >
              {state === "done" ? "✓" : index + 1}
            </span>
            <span className={cx(state === "todo" ? "text-ink-subtle" : "text-ink", state === "current" && "font-semibold")}>
              {step.label}
              {state === "current" && "…"}
              <span className="sr-only">{state === "done" ? " (done)" : state === "current" ? " (in progress)" : ""}</span>
            </span>
          </li>
        );
      })}
    </ol>
  );
}

function QuickMatchPage() {
  const router = useRouter();

  const [jobTitle, setJobTitle] = useState("");
  const [jobDescription, setJobDescription] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [topK, setTopK] = useState(3);

  const [errors, setErrors] = useState<FormErrors>({});
  const [step, setStep] = useState<Step | null>(null);
  const [submitError, setSubmitError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const newErrors: FormErrors = {};
    if (!jobTitle.trim()) newErrors.jobTitle = "Enter the job title.";
    if (!jobDescription.trim()) newErrors.jobDescription = "Paste the job description.";
    if (files.length === 0) newErrors.files = "Add at least one CV.";
    setErrors(newErrors);
    if (Object.keys(newErrors).length > 0) return;

    setSubmitError(null);
    try {
      setStep("creating-job");
      const job = await createJob({ title: jobTitle, description: jobDescription });

      setStep("importing-cvs");
      const importResult = await importApplications(job.job_id, files);
      const successCount = importResult.results.filter((result) => result.status === "success").length;
      if (successCount === 0) {
        const reasons = importResult.results.map((r) => `${r.filename}: ${r.message}`).join(" ");
        throw new Error(`None of the CVs could be read. ${reasons}`);
      }

      // Screening runs in the background; the applications page shows progress and results. The job
      // and CVs are saved at this point, so even if queueing fails we go there (where it can be
      // re-run) rather than let a retry here create a duplicate job.
      setStep("queueing");
      let query = "";
      try {
        await runScreening(job.job_id, { top_k: Math.min(topK, successCount) });
      } catch {
        query = "?screening=not-started";
      }
      router.push(`/jobs/${job.job_id}/applications${query}`);
    } catch (err) {
      setSubmitError(errorMessage(err));
      setStep(null);
    }
  }

  const busy = step !== null;

  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader
        title="Quick match"
        description="Paste a job description and drop in the CVs you have. Each candidate is ranked against the role, with the reasons shown."
      />

      <form onSubmit={handleSubmit} noValidate>
        <Panel>
          <div className="space-y-5">
            <Field label="Job title" error={errors.jobTitle}>
              {(control) => (
                <Input {...control} value={jobTitle} onChange={(e) => setJobTitle(e.target.value)} placeholder="e.g. Machine learning engineer" disabled={busy} />
              )}
            </Field>
            <Field label="Job description" error={errors.jobDescription}>
              {(control) => (
                <Textarea
                  {...control}
                  value={jobDescription}
                  onChange={(e) => setJobDescription(e.target.value)}
                  placeholder="Paste the full description, including required skills and experience."
                  rows={9}
                  disabled={busy}
                />
              )}
            </Field>
            <UploadForm files={files} onFilesChange={setFiles} error={errors.files} disabled={busy} />
            <div className="max-w-sm">
              <TopKSelector value={topK} onChange={setTopK} disabled={busy} />
            </div>
          </div>

          {submitError && (
            <Alert tone="error" className="mt-5">
              {submitError}
            </Alert>
          )}

          <div className="mt-6 flex flex-col gap-4 border-t border-line pt-5 sm:flex-row sm:items-center sm:justify-between">
            {busy && step ? <StepList current={step} /> : <p className="text-sm text-ink-muted">Saved as a draft job you can reopen any time.</p>}
            <Button type="submit" loading={busy} className="sm:min-w-44">
              {busy ? "Working…" : "Rank candidates"}
            </Button>
          </div>
        </Panel>
      </form>
    </div>
  );
}

export default function Page() {
  return (
    <RequireRole role="hr">
      <QuickMatchPage />
    </RequireRole>
  );
}
