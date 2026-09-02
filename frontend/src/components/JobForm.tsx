"use client";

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
  id,
  label,
  value,
  onChange,
  disabled,
  placeholder,
}: {
  id: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  disabled?: boolean;
  placeholder?: string;
}) {
  return (
    <div>
      <label htmlFor={id} className="mb-1.5 block text-sm font-medium text-gray-700">
        {label}
      </label>
      <input
        id={id}
        type="text"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        disabled={disabled}
        placeholder={placeholder}
        className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500 disabled:bg-gray-50"
      />
    </div>
  );
}

function ListField({
  id,
  label,
  hint,
  value,
  onChange,
  disabled,
  rows = 3,
}: {
  id: string;
  label: string;
  hint?: string;
  value: string[];
  onChange: (value: string[]) => void;
  disabled?: boolean;
  rows?: number;
}) {
  return (
    <div>
      <label htmlFor={id} className="mb-1.5 block text-sm font-medium text-gray-700">
        {label}
      </label>
      {hint && <p className="mb-1.5 text-xs text-gray-400">{hint}</p>}
      <textarea
        id={id}
        value={value.join("\n")}
        onChange={(e) => onChange(linesToList(e.target.value))}
        disabled={disabled}
        rows={rows}
        className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500 disabled:bg-gray-50"
      />
    </div>
  );
}

export default function JobForm({ value, onChange, disabled }: JobFormProps) {
  function set<K extends keyof JobFormValue>(key: K, next: JobFormValue[K]) {
    onChange({ ...value, [key]: next });
  }

  return (
    <div className="space-y-5">
      <TextField
        id="job-title"
        label="Job Title"
        value={value.title}
        onChange={(v) => set("title", v)}
        disabled={disabled}
        placeholder="e.g. Backend Developer"
      />

      <div>
        <label htmlFor="job-description" className="mb-1.5 block text-sm font-medium text-gray-700">
          Job Description
        </label>
        <textarea
          id="job-description"
          value={value.description}
          onChange={(e) => set("description", e.target.value)}
          disabled={disabled}
          rows={8}
          placeholder="Describe the role, team, and mission..."
          className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500 disabled:bg-gray-50"
        />
      </div>

      <ListField
        id="job-responsibilities"
        label="Responsibilities"
        hint="One responsibility per line"
        value={value.responsibilities}
        onChange={(v) => set("responsibilities", v)}
        disabled={disabled}
      />

      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
        <ListField
          id="job-required-skills"
          label="Required Skills"
          hint="One skill per line"
          value={value.required_skills}
          onChange={(v) => set("required_skills", v)}
          disabled={disabled}
        />
        <ListField
          id="job-preferred-skills"
          label="Preferred Skills"
          hint="One skill per line"
          value={value.preferred_skills}
          onChange={(v) => set("preferred_skills", v)}
          disabled={disabled}
        />
      </div>

      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
        <TextField
          id="job-required-experience"
          label="Required Experience"
          value={value.required_experience}
          onChange={(v) => set("required_experience", v)}
          disabled={disabled}
          placeholder="e.g. 2+ years"
        />
        <TextField
          id="job-education"
          label="Education Requirement"
          value={value.education_requirement}
          onChange={(v) => set("education_requirement", v)}
          disabled={disabled}
          placeholder="e.g. Bachelor's degree preferred"
        />
      </div>

      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
        <TextField
          id="job-location"
          label="Location"
          value={value.location}
          onChange={(v) => set("location", v)}
          disabled={disabled}
          placeholder="e.g. New York, NY"
        />
        <div>
          <label htmlFor="job-work-type" className="mb-1.5 block text-sm font-medium text-gray-700">
            Work Type
          </label>
          <select
            id="job-work-type"
            value={value.work_type}
            onChange={(e) => set("work_type", e.target.value as JobFormValue["work_type"])}
            disabled={disabled}
            className="w-full rounded-lg border border-gray-300 bg-white px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500 disabled:bg-gray-50"
          >
            <option value="">Not specified</option>
            <option value="remote">Remote</option>
            <option value="hybrid">Hybrid</option>
            <option value="onsite">Onsite</option>
          </select>
        </div>
      </div>

      <ListField
        id="job-screening-questions"
        label="Initial Screening Questions"
        hint="One question per line"
        value={value.screening_questions}
        onChange={(v) => set("screening_questions", v)}
        disabled={disabled}
      />
    </div>
  );
}
