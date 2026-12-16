import { Badge, type BadgeTone } from "@/components/ui/Badge";
import type { JobStatus } from "@/types/job";

const JOB_STATUS: Record<JobStatus, { label: string; tone: BadgeTone }> = {
  draft: { label: "Draft", tone: "neutral" },
  published: { label: "Published", tone: "primary" },
  closed: { label: "Closed", tone: "danger" },
};

export default function JobStatusBadge({ status }: { status: JobStatus }) {
  const { label, tone } = JOB_STATUS[status];
  return <Badge tone={tone}>{label}</Badge>;
}
