"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ApiError,
  applyToJob,
  closeJob,
  createJob,
  deleteJob,
  getJob,
  getJobApplications,
  getLatestScreeningRun,
  getMyApplications,
  getMyProfile,
  listJobs,
  publishJob,
  runScreening,
  unpublishJob,
  updateApplicationStatus,
  updateJob,
  uploadMyResume,
} from "@/services/api";
import type { ApplicationForHR, ApplicationStatus } from "@/types/application";
import type { Job, JobCreateRequest, JobUpdateRequest } from "@/types/job";
import { isScreeningRunActive, type ScreeningRun } from "@/types/screening";

export const queryKeys = {
  jobs: ["jobs"] as const,
  job: (jobId: number) => ["jobs", jobId] as const,
  jobApplications: (jobId: number) => ["jobs", jobId, "applications"] as const,
  latestScreeningRun: (jobId: number) => ["jobs", jobId, "screening-runs", "latest"] as const,
  myApplications: ["me", "applications"] as const,
  myProfile: ["me", "profile"] as const,
};

/** Resolve a 404 to null: "doesn't exist yet" is a normal state, not an error. */
async function nullIfNotFound<T>(request: Promise<T>): Promise<T | null> {
  try {
    return await request;
  } catch (err) {
    if (err instanceof ApiError && err.status === 404) return null;
    throw err;
  }
}

const SCREENING_POLL_MS = 2000;

// --- Jobs ---------------------------------------------------------------------------------

export function useJobs() {
  return useQuery({ queryKey: queryKeys.jobs, queryFn: listJobs });
}

export function useJob(jobId: number) {
  return useQuery({ queryKey: queryKeys.job(jobId), queryFn: () => getJob(jobId), enabled: Number.isFinite(jobId) });
}

export function useCreateJob() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: JobCreateRequest) => createJob(payload),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.jobs }),
  });
}

function useJobWrite<TVars>(jobId: number, write: (vars: TVars) => Promise<Job>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: write,
    onSuccess: (job) => {
      queryClient.setQueryData(queryKeys.job(jobId), job);
      queryClient.invalidateQueries({ queryKey: queryKeys.jobs, exact: true });
    },
  });
}

export function useUpdateJob(jobId: number) {
  return useJobWrite(jobId, (payload: JobUpdateRequest) => updateJob(jobId, payload));
}

export function useJobTransition(jobId: number) {
  return useJobWrite(jobId, (action: "publish" | "unpublish" | "close") =>
    action === "publish" ? publishJob(jobId) : action === "unpublish" ? unpublishJob(jobId) : closeJob(jobId)
  );
}

export function useDeleteJob(jobId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => deleteJob(jobId),
    onSuccess: () => {
      queryClient.removeQueries({ queryKey: queryKeys.job(jobId) });
      queryClient.invalidateQueries({ queryKey: queryKeys.jobs, exact: true });
    },
  });
}

// --- Applications and screening (HR) -------------------------------------------------------

export function useJobApplications(jobId: number) {
  return useQuery({ queryKey: queryKeys.jobApplications(jobId), queryFn: () => getJobApplications(jobId) });
}

export function useUpdateApplicationStatus(jobId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ applicationId, status }: { applicationId: number; status: ApplicationStatus }) =>
      updateApplicationStatus(applicationId, status),
    onSuccess: (updated) =>
      queryClient.setQueryData<ApplicationForHR[]>(queryKeys.jobApplications(jobId), (prev) =>
        prev?.map((a) => (a.id === updated.id ? updated : a))
      ),
  });
}

/** The job's latest screening run (null if none), polled while it is queued or running. */
export function useLatestScreeningRun(jobId: number) {
  return useQuery({
    queryKey: queryKeys.latestScreeningRun(jobId),
    queryFn: () => nullIfNotFound(getLatestScreeningRun(jobId)),
    refetchInterval: (query) => {
      const run = query.state.data;
      return run && isScreeningRunActive(run) ? SCREENING_POLL_MS : false;
    },
  });
}

export function useRunScreening(jobId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (topK: number) => runScreening(jobId, { top_k: topK }),
    onSuccess: (run: ScreeningRun) => queryClient.setQueryData(queryKeys.latestScreeningRun(jobId), run),
  });
}

// --- Candidate portal ----------------------------------------------------------------------

export function useMyApplications() {
  return useQuery({ queryKey: queryKeys.myApplications, queryFn: getMyApplications });
}

/** The candidate's profile, or null before they upload a resume. */
export function useMyProfile() {
  return useQuery({ queryKey: queryKeys.myProfile, queryFn: () => nullIfNotFound(getMyProfile()) });
}

export function useUploadResume() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (file: File) => uploadMyResume(file),
    onSuccess: (profile) => queryClient.setQueryData(queryKeys.myProfile, profile),
  });
}

export function useApplyToJob() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (jobId: number) => applyToJob(jobId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.myApplications }),
  });
}
