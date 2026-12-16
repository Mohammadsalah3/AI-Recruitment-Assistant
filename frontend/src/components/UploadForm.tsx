"use client";

import { useId, useRef, useState } from "react";
import { cx } from "@/lib/cx";

function isPdf(file: File): boolean {
  return file.type === "application/pdf" || file.name.toLowerCase().endsWith(".pdf");
}

interface UploadFormProps {
  files: File[];
  onFilesChange: (files: File[]) => void;
  error?: string;
  disabled?: boolean;
}

export default function UploadForm({ files, onFilesChange, error, disabled }: UploadFormProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [rejectedFiles, setRejectedFiles] = useState<string[]>([]);
  const [dragging, setDragging] = useState(false);
  const labelId = useId();
  const hintId = useId();
  const errorId = useId();

  function addFiles(selected: File[]) {
    const accepted = selected.filter(isPdf);
    const merged = [...files];
    for (const file of accepted) {
      if (!merged.some((existing) => existing.name === file.name && existing.size === file.size)) merged.push(file);
    }
    onFilesChange(merged);
    setRejectedFiles(selected.filter((f) => !isPdf(f)).map((f) => f.name));
  }

  return (
    <div role="group" aria-labelledby={labelId}>
      <p id={labelId} className="mb-1.5 text-sm font-medium text-ink">
        CVs
      </p>
      <div
        onDragOver={(e) => {
          e.preventDefault();
          if (!disabled) setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          if (!disabled) addFiles(Array.from(e.dataTransfer.files ?? []));
        }}
        className={cx(
          "rounded-panel border-2 border-dashed transition-colors",
          dragging ? "border-primary bg-primary-soft" : "border-line-strong bg-sunken/50",
          disabled && "opacity-60"
        )}
      >
        <button
          type="button"
          disabled={disabled}
          onClick={() => inputRef.current?.click()}
          aria-describedby={[hintId, error ? errorId : null].filter(Boolean).join(" ")}
          className="flex w-full flex-col items-center justify-center rounded-panel px-6 py-8 text-center disabled:cursor-not-allowed"
        >
          <span className="text-sm font-semibold text-primary">Choose PDF files</span>
          <span id={hintId} className="mt-1 text-xs text-ink-muted">
            or drop them here. One CV per file, PDF only.
          </span>
        </button>
        <input
          ref={inputRef}
          type="file"
          accept="application/pdf"
          multiple
          disabled={disabled}
          tabIndex={-1}
          className="sr-only"
          aria-hidden="true"
          onChange={(e) => {
            addFiles(Array.from(e.target.files ?? []));
            e.target.value = "";
          }}
        />
      </div>

      {error && (
        <p id={errorId} className="mt-1.5 text-sm text-danger">
          {error}
        </p>
      )}
      {rejectedFiles.length > 0 && (
        <p role="status" className="mt-1.5 text-sm text-warning">
          Skipped {rejectedFiles.length === 1 ? "a file that isn't" : "files that aren't"} a PDF: {rejectedFiles.join(", ")}
        </p>
      )}

      {files.length > 0 && (
        <ul aria-label="Selected CVs" className="mt-3 divide-y divide-line rounded-control border border-line bg-surface">
          {files.map((file, index) => (
            <li key={`${file.name}-${index}`} className="flex items-center justify-between gap-3 px-3 py-2 text-sm">
              <span className="truncate text-ink">{file.name}</span>
              <button
                type="button"
                disabled={disabled}
                onClick={() => onFilesChange(files.filter((_, i) => i !== index))}
                className="shrink-0 rounded-control px-2 py-1 text-xs font-semibold text-ink-muted hover:bg-danger-soft hover:text-danger disabled:opacity-50"
              >
                Remove<span className="sr-only"> {file.name}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
