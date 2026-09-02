import type { ApplicationStatus } from "@/types/application";

const STYLES: Record<ApplicationStatus, string> = {
  applied: "bg-gray-100 text-gray-600",
  screening: "bg-amber-100 text-amber-700",
  shortlisted: "bg-indigo-100 text-indigo-700",
  interview: "bg-blue-100 text-blue-700",
  rejected: "bg-rose-100 text-rose-700",
};

const LABELS: Record<ApplicationStatus, string> = {
  applied: "Applied",
  screening: "Screening",
  shortlisted: "Shortlisted",
  interview: "Interview",
  rejected: "Rejected",
};

export default function ApplicationStatusBadge({ status }: { status: ApplicationStatus }) {
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${STYLES[status]}`}>
      {LABELS[status]}
    </span>
  );
}
