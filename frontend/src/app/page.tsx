"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import RequireRole from "@/components/RequireRole";
import UploadForm from "@/components/UploadForm";
import TopKSelector from "@/components/TopKSelector";
import LoadingSpinner from "@/components/LoadingSpinner";
import { ApiError, createJob, importApplications, runScreening } from "@/services/api";

type SubmitStep = "idle" | "creating-job" | "importing-cvs" | "queueing";

const STEP_LABELS: Record<SubmitStep, string | undefined> = {
  idle: undefined,
  "creating-job": "Saving job description...",
  "importing-cvs": "Uploading and reading CVs...",
  queueing: "Starting AI screening...",
};

interface FormErrors {
  jobTitle?: string;
  jobDescription?: string;
  files?: string;
}

function HomePage() {
  const router = useRouter();

  const [jobTitle, setJobTitle] = useState("");
  const [jobDescription, setJobDescription] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [topK, setTopK] = useState(3);

  const [errors, setErrors] = useState<FormErrors>({});
  const [step, setStep] = useState<SubmitStep>("idle");
  const [submitError, setSubmitError] = useState<string | null>(null);

  const isSubmitting = step !== "idle";

  async function handleAnalyze() {
    const newErrors: FormErrors = {};
    if (!jobTitle.trim()) newErrors.jobTitle = "Job title is required.";
    if (!jobDescription.trim()) newErrors.jobDescription = "Job description is required.";
    if (files.length === 0) newErrors.files = "Please upload at least one CV file.";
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
        throw new Error(`None of the CVs could be processed. ${reasons}`);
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
      setSubmitError(
        err instanceof ApiError || err instanceof Error ? err.message : "Something went wrong. Please try again."
      );
      setStep("idle");
    }
  }

  return (
    <div className="mx-auto max-w-3xl">
      <div className="mb-8">
        <h1 className="text-2xl font-semibold text-gray-900">Find your best-fit candidates</h1>
        <p className="mt-1 text-sm text-gray-500">
          Paste a job description, upload CVs, and let AI rank and analyze your candidates.
        </p>
      </div>

      <div className="space-y-6 rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
        <div>
          <label htmlFor="job-title" className="mb-2 block text-sm font-medium text-gray-700">
            Job Title
          </label>
          <input
            id="job-title"
            type="text"
            value={jobTitle}
            onChange={(e) => setJobTitle(e.target.value)}
            placeholder="e.g. AI Engineer"
            disabled={isSubmitting}
            className={`w-full rounded-lg border px-3 py-2 text-sm focus:outline-none focus:ring-1 disabled:bg-gray-50 ${
              errors.jobTitle
                ? "border-rose-400 focus:border-rose-400 focus:ring-rose-400"
                : "border-gray-300 focus:border-indigo-500 focus:ring-indigo-500"
            }`}
          />
          {errors.jobTitle && <p className="mt-1 text-sm text-rose-600">{errors.jobTitle}</p>}
        </div>

        <div>
          <label htmlFor="job-description" className="mb-2 block text-sm font-medium text-gray-700">
            Job Description
          </label>
          <textarea
            id="job-description"
            value={jobDescription}
            onChange={(e) => setJobDescription(e.target.value)}
            placeholder="Paste the full job description here..."
            rows={10}
            disabled={isSubmitting}
            className={`w-full rounded-lg border px-3 py-2 text-sm focus:outline-none focus:ring-1 disabled:bg-gray-50 ${
              errors.jobDescription
                ? "border-rose-400 focus:border-rose-400 focus:ring-rose-400"
                : "border-gray-300 focus:border-indigo-500 focus:ring-indigo-500"
            }`}
          />
          {errors.jobDescription && <p className="mt-1 text-sm text-rose-600">{errors.jobDescription}</p>}
        </div>

        <UploadForm files={files} onFilesChange={setFiles} error={errors.files} disabled={isSubmitting} />

        <div className="max-w-xs">
          <TopKSelector value={topK} onChange={setTopK} disabled={isSubmitting} />
        </div>

        {submitError && (
          <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
            {submitError}
          </div>
        )}

        {isSubmitting ? (
          <LoadingSpinner label={STEP_LABELS[step]} />
        ) : (
          <button
            type="button"
            onClick={handleAnalyze}
            className="w-full rounded-lg bg-indigo-600 px-4 py-3 text-sm font-semibold text-white hover:bg-indigo-700"
          >
            Analyze Candidates
          </button>
        )}
      </div>
    </div>
  );
}

export default function Page() {
  return (
    <RequireRole role="hr">
      <HomePage />
    </RequireRole>
  );
}
