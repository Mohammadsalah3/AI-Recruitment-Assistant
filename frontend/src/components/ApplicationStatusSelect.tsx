import { APPLICATION_STATUS } from "@/components/ApplicationStatusBadge";
import { Select } from "@/components/ui/Field";
import type { ApplicationStatus } from "@/types/application";

const ORDER: ApplicationStatus[] = ["applied", "screening", "shortlisted", "interview", "rejected"];

interface ApplicationStatusSelectProps {
  value: ApplicationStatus;
  onChange: (status: ApplicationStatus) => void;
  candidateName: string;
  disabled?: boolean;
}

/** Compact status picker; its accessible name says whose status it changes. */
export default function ApplicationStatusSelect({ value, onChange, candidateName, disabled }: ApplicationStatusSelectProps) {
  return (
    <Select
      aria-label={`Status for ${candidateName}`}
      value={value}
      disabled={disabled}
      onChange={(e) => onChange(e.target.value as ApplicationStatus)}
      className="h-8 !w-auto min-w-36 py-0 text-sm"
    >
      {ORDER.map((status) => (
        <option key={status} value={status}>
          {APPLICATION_STATUS[status].label}
        </option>
      ))}
    </Select>
  );
}
