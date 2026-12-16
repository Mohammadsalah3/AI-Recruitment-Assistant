import { Field, Select } from "@/components/ui/Field";

const OPTIONS = [1, 2, 3, 5, 10, 15, 20];

interface TopKSelectorProps {
  value: number;
  onChange: (value: number) => void;
  disabled?: boolean;
}

export default function TopKSelector({ value, onChange, disabled }: TopKSelectorProps) {
  return (
    <Field label="Candidates to analyze in depth" hint="All CVs are ranked; the top ones also get an AI write-up and interview questions.">
      {(control) => (
        <Select {...control} value={value} disabled={disabled} onChange={(e) => onChange(Number(e.target.value))}>
          {OPTIONS.map((option) => (
            <option key={option} value={option}>
              Top {option}
            </option>
          ))}
        </Select>
      )}
    </Field>
  );
}
