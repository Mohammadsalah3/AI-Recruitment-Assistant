import { Badge, type BadgeTone } from "@/components/ui/Badge";
import type { ApplicationStatus } from "@/types/application";

export const APPLICATION_STATUS: Record<ApplicationStatus, { label: string; tone: BadgeTone }> = {
  applied: { label: "Applied", tone: "neutral" },
  screening: { label: "Screening", tone: "info" },
  shortlisted: { label: "Shortlisted", tone: "highlight" },
  interview: { label: "Interview", tone: "primary" },
  rejected: { label: "Not selected", tone: "danger" },
};

export default function ApplicationStatusBadge({ status }: { status: ApplicationStatus }) {
  const { label, tone } = APPLICATION_STATUS[status];
  return <Badge tone={tone}>{label}</Badge>;
}
