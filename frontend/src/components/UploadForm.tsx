"use client";

import { useRef, useState } from "react";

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

  function addFiles(selected: File[]) {
    const accepted: File[] = [];
    const rejected: string[] = [];
    for (const file of selected) {
      if (isPdf(file)) {
        accepted.push(file);
      } else {
        rejected.push(file.name);
      }
    }

    const merged = [...files];
    for (const file of accepted) {
      if (!merged.some((existing) => existing.name === file.name && existing.size === file.size)) {
        merged.push(file);
      }
    }

    onFilesChange(merged);
    setRejectedFiles(rejected);
  }

  function handleFileSelect(e: React.ChangeEvent<HTMLInputElement>) {
    addFiles(Array.from(e.target.files ?? []));
    if (inputRef.current) inputRef.current.value = "";
  }

  function handleDrop(e: React.DragEvent<HTMLDivElement>) {
    e.preventDefault();
    if (disabled) return;
    addFiles(Array.from(e.dataTransfer.files ?? []));
  }

  function removeFile(index: number) {
    onFilesChange(files.filter((_, i) => i !== index));
  }

  return (
    <div>
      <label className="mb-2 block text-sm font-medium text-gray-700">CV Files (PDF only)</label>
      <div
        onClick={() => !disabled && inputRef.current?.click()}
        onDragOver={(e) => e.preventDefault()}
        onDrop={handleDrop}
        className={`flex flex-col items-center justify-center rounded-lg border-2 border-dashed px-6 py-8 text-center ${
          disabled
            ? "cursor-not-allowed border-gray-200 bg-gray-50 opacity-60"
            : "cursor-pointer border-gray-300 bg-gray-50 hover:border-indigo-400"
        }`}
      >
        <p className="text-sm text-gray-600">
          <span className="font-medium text-indigo-600">Click to upload</span> or drag and drop
        </p>
        <p className="mt-1 text-xs text-gray-400">PDF files only, multiple files supported</p>
        <input
          ref={inputRef}
          type="file"
          accept="application/pdf"
          multiple
          disabled={disabled}
          className="hidden"
          onChange={handleFileSelect}
        />
      </div>

      {error && <p className="mt-2 text-sm text-rose-600">{error}</p>}
      {rejectedFiles.length > 0 && (
        <p className="mt-2 text-sm text-amber-600">
          Skipped non-PDF file{rejectedFiles.length > 1 ? "s" : ""}: {rejectedFiles.join(", ")}
        </p>
      )}

      {files.length > 0 && (
        <ul className="mt-3 space-y-2">
          {files.map((file, index) => (
            <li
              key={`${file.name}-${index}`}
              className="flex items-center justify-between rounded-lg border border-gray-200 bg-white px-3 py-2 text-sm"
            >
              <span className="truncate text-gray-700">{file.name}</span>
              <button
                type="button"
                disabled={disabled}
                onClick={() => removeFile(index)}
                className="ml-3 shrink-0 text-gray-400 hover:text-rose-600 disabled:opacity-50"
                aria-label={`Remove ${file.name}`}
              >
                ✕
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
