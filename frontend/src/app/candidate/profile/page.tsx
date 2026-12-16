"use client";

import { useRef, useState } from "react";
import RequireRole from "@/components/RequireRole";
import LoadingSpinner from "@/components/LoadingSpinner";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { PageHeader } from "@/components/ui/PageHeader";
import { Panel } from "@/components/ui/Panel";
import { useMyProfile, useUploadResume } from "@/hooks/queries";
import { cx } from "@/lib/cx";
import { downloadMyResume, errorMessage } from "@/services/api";

function isPdf(file: File): boolean {
  return file.type === "application/pdf" || file.name.toLowerCase().endsWith(".pdf");
}

function Fact({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="grid gap-1 py-3 sm:grid-cols-[10rem_1fr] sm:gap-4">
      <dt className="text-sm font-semibold text-ink">{label}</dt>
      <dd className="text-sm text-ink-muted">{children}</dd>
    </div>
  );
}

function CandidateProfilePage() {
  const { data: profile, error: loadError, isPending } = useMyProfile();
  const upload = useUploadResume();
  const inputRef = useRef<HTMLInputElement>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const [isDownloading, setIsDownloading] = useState(false);
  const [dragging, setDragging] = useState(false);

  function handleFile(file: File | undefined) {
    if (!file) return;
    if (!isPdf(file)) {
      setFileError("That file isn't a PDF. Export your CV as PDF and try again.");
      return;
    }
    setFileError(null);
    upload.mutate(file);
  }

  async function handleDownload() {
    setIsDownloading(true);
    try {
      await downloadMyResume();
    } catch (err) {
      setFileError(errorMessage(err, "Couldn't open your CV."));
    } finally {
      setIsDownloading(false);
    }
  }

  if (loadError) {
    return (
      <div className="mx-auto max-w-2xl">
        <Alert tone="error">{errorMessage(loadError, "Couldn't load your profile.")}</Alert>
      </div>
    );
  }
  if (isPending) return <LoadingSpinner label="Loading profile…" />;

  const extracted = profile?.extracted_data;
  const errorText = fileError ?? (upload.error ? errorMessage(upload.error, "Couldn't upload your CV.") : null);

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <PageHeader
        title="Profile"
        description="Your CV is your application: it's what we send when you apply to a role."
      />

      <Panel title="Your CV">
        <div
          onDragOver={(e) => {
            e.preventDefault();
            if (!upload.isPending) setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            if (!upload.isPending) handleFile(e.dataTransfer.files?.[0]);
          }}
          className={cx(
            "rounded-panel border-2 border-dashed transition-colors",
            dragging ? "border-primary bg-primary-soft" : "border-line-strong bg-sunken/50"
          )}
        >
          <button
            type="button"
            onClick={() => inputRef.current?.click()}
            disabled={upload.isPending}
            className="flex w-full flex-col items-center px-6 py-8 text-center disabled:cursor-not-allowed"
          >
            <span className="text-sm font-semibold text-primary">
              {upload.isPending ? "Reading your CV…" : profile?.has_resume ? "Replace CV" : "Choose your CV"}
            </span>
            <span className="mt-1 text-xs text-ink-muted">or drop a PDF here. A new upload replaces the old one.</span>
          </button>
          <input
            ref={inputRef}
            type="file"
            accept="application/pdf"
            tabIndex={-1}
            aria-hidden="true"
            className="sr-only"
            onChange={(e) => {
              handleFile(e.target.files?.[0]);
              e.target.value = "";
            }}
          />
        </div>

        {errorText && (
          <Alert tone="error" className="mt-3">
            {errorText}
          </Alert>
        )}
        {upload.isSuccess && !errorText && (
          <Alert tone="success" className="mt-3">
            CV uploaded. Your profile below is updated.
          </Alert>
        )}

        {profile?.has_resume && (
          <div className="mt-4 flex items-center justify-between gap-3 rounded-control border border-line px-3 py-2 text-sm">
            <span className="truncate text-ink">{profile.resume_filename ?? "resume.pdf"}</span>
            <Button variant="ghost" size="sm" onClick={handleDownload} loading={isDownloading}>
              Download
            </Button>
          </div>
        )}
      </Panel>

      {profile && extracted ? (
        <Panel title="What we read from your CV" description="Recruiters see this summary alongside your CV.">
          <dl className="divide-y divide-line">
            <Fact label="Name">{profile.name}</Fact>
            {extracted.current_title && <Fact label="Current title">{extracted.current_title}</Fact>}
            {extracted.years_of_experience && <Fact label="Experience">{extracted.years_of_experience}</Fact>}
            {extracted.skills.length > 0 && (
              <Fact label="Skills">
                <ul className="flex flex-wrap gap-1.5">
                  {extracted.skills.map((skill) => (
                    <li key={skill} className="rounded-full border border-line bg-sunken px-2.5 py-0.5 text-xs font-medium text-ink">
                      {skill}
                    </li>
                  ))}
                </ul>
              </Fact>
            )}
            {extracted.experience_summary && (
              <Fact label="Summary">
                <span className="whitespace-pre-line leading-relaxed">{extracted.experience_summary}</span>
              </Fact>
            )}
          </dl>
        </Panel>
      ) : (
        !profile && (
          <p className="text-sm text-ink-muted">
            Once you upload a CV, you&apos;ll see what we read from it here, and you can apply to any open role.
          </p>
        )
      )}
    </div>
  );
}

export default function Page() {
  return (
    <RequireRole role="candidate">
      <CandidateProfilePage />
    </RequireRole>
  );
}
