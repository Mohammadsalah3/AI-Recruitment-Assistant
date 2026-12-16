"use client";

import { useParams } from "next/navigation";
import RequireRole from "@/components/RequireRole";
import LoadingSpinner from "@/components/LoadingSpinner";
import ApplicationStatusBadge from "@/components/ApplicationStatusBadge";
import { Alert } from "@/components/ui/Alert";
import { Button, ButtonLink } from "@/components/ui/Button";
import { PageHeader } from "@/components/ui/PageHeader";
import { Panel } from "@/components/ui/Panel";
import { useApplyToJob, useJob, useMyApplications, useMyProfile } from "@/hooks/queries";
import { jobFacts } from "@/lib/jobFacts";
import { errorMessage } from "@/services/api";

function ListSection({ title, items }: { title: string; items: string[] }) {
  if (items.length === 0) return null;
  return (
    <section>
      <h2 className="text-base font-semibold text-ink">{title}</h2>
      <ul className="mt-2 list-disc space-y-1 pl-5 text-sm leading-relaxed text-ink-muted">
        {items.map((item, idx) => (
          <li key={idx}>{item}</li>
        ))}
      </ul>
    </section>
  );
}

function ApplyAction({ jobId }: { jobId: number }) {
  const { data: applications } = useMyApplications();
  const { data: profile, isPending: profilePending } = useMyProfile();
  const apply = useApplyToJob();

  const existing = applications?.find((a) => a.job_id === jobId);
  if (existing) {
    return (
      <p className="flex items-center gap-2 text-sm text-ink-muted">
        Applied <ApplicationStatusBadge status={existing.status} />
      </p>
    );
  }
  if (!profilePending && !profile?.has_resume) {
    return <ButtonLink href="/candidate/profile">Upload your CV to apply</ButtonLink>;
  }
  return (
    <div className="flex flex-col items-start gap-2 sm:items-end">
      <Button onClick={() => apply.mutate(jobId)} loading={apply.isPending} disabled={profilePending}>
        {apply.isPending ? "Applying…" : "Apply with my CV"}
      </Button>
      {apply.error && <Alert tone="error">{errorMessage(apply.error, "Couldn't submit your application.")}</Alert>}
    </div>
  );
}

function CandidateJobDetail() {
  const params = useParams<{ jobId: string }>();
  const jobId = Number(params.jobId);
  const { data: job, error } = useJob(jobId);

  if (error) {
    return (
      <div className="mx-auto max-w-3xl">
        <PageHeader back={{ href: "/candidate", label: "Open roles" }} title="Role not available" />
        <Alert tone="error">{errorMessage(error, "Couldn't load this role.")}</Alert>
      </div>
    );
  }
  if (!job) return <LoadingSpinner label="Loading role…" />;

  const facts = jobFacts(job);

  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader
        back={{ href: "/candidate", label: "Open roles" }}
        title={job.title}
        description={facts.length > 0 ? facts.join(", ") : undefined}
        actions={<ApplyAction jobId={jobId} />}
      />
      <Panel as="div">
        <div className="space-y-6">
          <p className="max-w-prose whitespace-pre-line text-sm leading-relaxed text-ink">{job.description}</p>
          <ListSection title="What you'll do" items={job.responsibilities} />
          <ListSection title="Required skills" items={job.required_skills} />
          <ListSection title="Nice to have" items={job.preferred_skills} />
          {job.education_requirement && (
            <section>
              <h2 className="text-base font-semibold text-ink">Education</h2>
              <p className="mt-2 text-sm text-ink-muted">{job.education_requirement}</p>
            </section>
          )}
        </div>
      </Panel>
    </div>
  );
}

export default function Page() {
  return (
    <RequireRole role="candidate">
      <CandidateJobDetail />
    </RequireRole>
  );
}
