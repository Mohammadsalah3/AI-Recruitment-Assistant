"use client";

import { useEffect, useRef, useState } from "react";
import RequireRole from "@/components/RequireRole";
import LoadingSpinner from "@/components/LoadingSpinner";
import { ApiError, downloadMyResume, getMyProfile, uploadMyResume } from "@/services/api";
import type { CandidateProfile } from "@/types/candidate";

function isPdf(file: File): boolean {
  return file.type === "application/pdf" || file.name.toLowerCase().endsWith(".pdf");
}

function CandidateProfilePage() {
  const [profile, setProfile] = useState<CandidateProfile | null>(null);
  const [notFound, setNotFound] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [uploadMessage, setUploadMessage] = useState<string | null>(null);
  const [isDownloading, setIsDownloading] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  function loadProfile() {
    getMyProfile()
      .then((data) => {
        setProfile(data);
        setNotFound(false);
      })
      .catch((err) => {
        if (err instanceof ApiError && err.status === 404) {
          setNotFound(true);
          return;
        }
        setLoadError(err instanceof ApiError || err instanceof Error ? err.message : "Failed to load profile.");
      });
  }

  useEffect(() => {
    loadProfile();
  }, []);

  async function handleFileSelected(file: File | undefined) {
    if (!file) return;
    if (!isPdf(file)) {
      setUploadError("Only PDF files are supported.");
      return;
    }
    setUploadError(null);
    setUploadMessage(null);
    setIsUploading(true);
    try {
      const updated = await uploadMyResume(file);
      setProfile(updated);
      setNotFound(false);
      setUploadMessage("Resume uploaded successfully.");
    } catch (err) {
      setUploadError(err instanceof ApiError || err instanceof Error ? err.message : "Failed to upload resume.");
    } finally {
      setIsUploading(false);
      if (inputRef.current) inputRef.current.value = "";
    }
  }

  async function handleDownload() {
    setIsDownloading(true);
    try {
      await downloadMyResume();
    } catch (err) {
      setUploadError(err instanceof ApiError || err instanceof Error ? err.message : "Failed to download resume.");
    } finally {
      setIsDownloading(false);
    }
  }

  if (loadError) {
    return (
      <div className="mx-auto max-w-2xl rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
        {loadError}
      </div>
    );
  }

  if (!profile && !notFound) {
    return <LoadingSpinner label="Loading profile..." />;
  }

  const extracted = profile?.extracted_data;

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-gray-900">My Profile</h1>
        <p className="mt-1 text-sm text-gray-500">
          Upload your resume to build your profile. We&apos;ll use it whenever you apply to a job.
        </p>
      </div>

      <div className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
        <label className="mb-2 block text-sm font-medium text-gray-700">Resume (PDF)</label>
        <div
          onClick={() => !isUploading && inputRef.current?.click()}
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault();
            if (isUploading) return;
            handleFileSelected(e.dataTransfer.files?.[0]);
          }}
          className={`flex flex-col items-center justify-center rounded-lg border-2 border-dashed px-6 py-8 text-center ${
            isUploading
              ? "cursor-not-allowed border-gray-200 bg-gray-50 opacity-60"
              : "cursor-pointer border-gray-300 bg-gray-50 hover:border-indigo-400"
          }`}
        >
          <p className="text-sm text-gray-600">
            <span className="font-medium text-indigo-600">Click to upload</span> or drag and drop
          </p>
          <p className="mt-1 text-xs text-gray-400">PDF only. Uploading again replaces your current resume.</p>
          <input
            ref={inputRef}
            type="file"
            accept="application/pdf"
            disabled={isUploading}
            className="hidden"
            onChange={(e) => handleFileSelected(e.target.files?.[0])}
          />
        </div>

        {isUploading && <p className="mt-3 text-sm text-gray-500">Parsing resume...</p>}
        {uploadError && <p className="mt-3 text-sm text-rose-600">{uploadError}</p>}
        {uploadMessage && <p className="mt-3 text-sm text-emerald-600">{uploadMessage}</p>}

        {profile?.has_resume && (
          <div className="mt-4 flex items-center justify-between rounded-lg border border-gray-200 bg-gray-50 px-3 py-2 text-sm">
            <span className="truncate text-gray-700">{profile.resume_filename ?? "resume.pdf"}</span>
            <button
              type="button"
              onClick={handleDownload}
              disabled={isDownloading}
              className="shrink-0 font-medium text-indigo-600 hover:underline disabled:opacity-60"
            >
              {isDownloading ? "Downloading..." : "Download"}
            </button>
          </div>
        )}
      </div>

      {notFound && (
        <div className="rounded-xl border border-dashed border-gray-300 bg-white p-6 text-center text-sm text-gray-500">
          No profile yet. Upload your resume above to create one.
        </div>
      )}

      {profile && extracted && (
        <div className="space-y-4 rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
          <div>
            <h2 className="text-sm font-semibold text-gray-900">Name</h2>
            <p className="mt-1 text-sm text-gray-700">{profile.name}</p>
          </div>
          {extracted.current_title && (
            <div>
              <h2 className="text-sm font-semibold text-gray-900">Current Title</h2>
              <p className="mt-1 text-sm text-gray-700">{extracted.current_title}</p>
            </div>
          )}
          {extracted.years_of_experience && (
            <div>
              <h2 className="text-sm font-semibold text-gray-900">Experience</h2>
              <p className="mt-1 text-sm text-gray-700">{extracted.years_of_experience}</p>
            </div>
          )}
          {extracted.skills.length > 0 && (
            <div>
              <h2 className="text-sm font-semibold text-gray-900">Skills</h2>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {extracted.skills.map((skill) => (
                  <span key={skill} className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs text-indigo-700">
                    {skill}
                  </span>
                ))}
              </div>
            </div>
          )}
          {extracted.experience_summary && (
            <div>
              <h2 className="text-sm font-semibold text-gray-900">Summary</h2>
              <p className="mt-1 whitespace-pre-line text-sm text-gray-700">{extracted.experience_summary}</p>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default function Page() {
  return (
    <RequireRole role="candidate">
      <CandidateProfilePage />
    </RequireRole>
  );
}
