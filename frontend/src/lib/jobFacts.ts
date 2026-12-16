import type { Job } from "@/types/job";

const WORK_TYPE_LABEL: Record<string, string> = { remote: "Remote", hybrid: "Hybrid", onsite: "On-site" };

/** The short facts shown under a job title: location, work type, experience. */
export function jobFacts(job: Job): string[] {
  return [job.location, job.work_type ? WORK_TYPE_LABEL[job.work_type] : null, job.required_experience].filter(
    (fact): fact is string => Boolean(fact)
  );
}
