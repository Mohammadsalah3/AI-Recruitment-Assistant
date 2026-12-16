"use client";

import { Field, Input, Select, Textarea } from "@/components/ui/Field";
import type { WorkType } from "@/types/job";

export interface JobFormValue {
  title: string;
  description: string;
  responsibilities: string[];
  required_skills: string[];
  preferred_skills: string[];
  required_experience: string;
  education_requirement: string;
  location: string;
  work_type: WorkType | "";
  screening_questions: string[];
}

export const EMPTY_JOB_FORM_VALUE: JobFormValue = {
  title: "",
  description: "",
  responsibilities: [],
  required_skills: [],
  preferred_skills: [],
  required_experience: "",
  education_requirement: "",
  location: "",
  work_type: "",
  screening_questions: [],
};

function linesToList(value: string): string[] {
  return value
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean);
}

interface JobFormProps {
  value: JobFormValue;
  onChange: (value: JobFormValue) => void;
  disabled?: boolean;
}

function TextField({
  label,
  value,
  onChange,
  disabled,
  placeholder,
  error,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  disabled?: boolean;
  placeholder?: string;
  error?: string | null;
}) {
  return (
    <Field label={label} error={error}>
      {(control) => (
        <Input {...control} value={value} onChange={(e) => onChange(e.target.value)} disabled={disabled} placeholder={placeholder} />
      )}
    </Field>
  );
}

function ListField({
  label,
  hint,
  value,
  onChange,
  disabled,
  rows = 4,
}: {
  label: string;
  hint?: string;
  value: string[];
  onChange: (value: string[]) => void;
  disabled?: boolean;
  rows?: number;
}) {
  return (
    <Field label={label} hint={hint}>
      {(control) => (
        <Textarea
          {...control}
          value={value.join("\n")}
          onChange={(e) => onChange(linesToList(e.target.value))}
          disabled={disabled}
          rows={rows}
        />
      )}
    </Field>
  );
}

export interface JobFormErrors {
  title?: string | null;
  description?: string | null;
}

export function validateJobForm(form: JobFormValue): JobFormErrors | null {
  const errors: JobFormErrors = {
    title: form.title.trim() ? null : "Enter a job title.",
    description: form.description.trim() ? null : "Enter a description.",
  };
  return errors.title || errors.description ? errors : null;
}

export default function JobForm({ value, onChange, disabled, errors }: JobFormProps & { errors?: JobFormErrors }) {
  function set<K extends keyof JobFormValue>(key: K, next: JobFormValue[K]) {
    onChange({ ...value, [key]: next });
  }

  return (
    <div className="space-y-5">
      <TextField
        label="Job title"
        value={value.title}
        onChange={(v) => set("title", v)}
        disabled={disabled}
        placeholder="e.g. Backend developer"
        error={errors?.title}
      />

      <Field label="Description" error={errors?.description}>
        {(control) => (
          <Textarea
            {...control}
            value={value.description}
            onChange={(e) => set("description", e.target.value)}
            disabled={disabled}
            rows={8}
            placeholder="What the role is, the team, and what success looks like."
          />
        )}
      </Field>

      <ListField
        label="Responsibilities"
        hint="One per line."
        value={value.responsibilities}
        onChange={(v) => set("responsibilities", v)}
        disabled={disabled}
      />

      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
        <ListField
          label="Required skills"
          hint="One per line. Screening checks candidates against these."
          value={value.required_skills}
          onChange={(v) => set("required_skills", v)}
          disabled={disabled}
        />
        <ListField
          label="Preferred skills"
          hint="One per line. Count for half as much as required skills."
          value={value.preferred_skills}
          onChange={(v) => set("preferred_skills", v)}
          disabled={disabled}
        />
      </div>

      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
        <TextField
          label="Required experience"
          value={value.required_experience}
          onChange={(v) => set("required_experience", v)}
          disabled={disabled}
          placeholder="e.g. 3 years"
        />
        <TextField
          label="Education"
          value={value.education_requirement}
          onChange={(v) => set("education_requirement", v)}
          disabled={disabled}
          placeholder="e.g. Bachelor's degree preferred"
        />
      </div>

      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
        <TextField
          label="Location"
          value={value.location}
          onChange={(v) => set("location", v)}
          disabled={disabled}
          placeholder="e.g. Amman, Jordan"
        />
        <Field label="Work type">
          {(control) => (
            <Select
              {...control}
              value={value.work_type}
              onChange={(e) => set("work_type", e.target.value as JobFormValue["work_type"])}
              disabled={disabled}
            >
              <option value="">Not specified</option>
              <option value="remote">Remote</option>
              <option value="hybrid">Hybrid</option>
              <option value="onsite">On-site</option>
            </Select>
          )}
        </Field>
      </div>

      <ListField
        label="Screening questions"
        hint="One per line. Questions you plan to ask every applicant."
        value={value.screening_questions}
        onChange={(v) => set("screening_questions", v)}
        disabled={disabled}
      />
    </div>
  );
}
