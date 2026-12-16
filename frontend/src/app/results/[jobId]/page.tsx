import { redirect } from "next/navigation";

// Quick Match results now live with the job's applications and screening runs.
export default async function LegacyResultsPage({ params }: { params: Promise<{ jobId: string }> }) {
  const { jobId } = await params;
  redirect(`/jobs/${encodeURIComponent(jobId)}/applications`);
}
