"use client";

import Link from "next/link";
import ApplicationStatusSelect from "@/components/ApplicationStatusSelect";
import RecommendationBadge from "@/components/RecommendationBadge";
import ScoreComposition from "@/components/ScoreComposition";
import { Badge } from "@/components/ui/Badge";
import { Button, buttonClasses } from "@/components/ui/Button";
import { cx } from "@/lib/cx";
import type { ApplicationStatus } from "@/types/application";
import type { ScreeningResult } from "@/types/screening";

type SkillTone = "matched" | "missing" | "extra";

const SKILL_TONES: Record<SkillTone, string> = {
  matched: "border-primary/30 bg-primary-soft text-primary-hover",
  missing: "border-danger/30 bg-danger-soft text-danger",
  extra: "border-line bg-surface text-ink-muted",
};

function SkillList({ title, skills, tone }: { title: string; skills: string[]; tone: SkillTone }) {
  if (skills.length === 0) return null;
  return (
    <div>
      <h4 className="text-sm font-semibold text-ink">{title}</h4>
      <ul className="mt-1.5 flex flex-wrap gap-1.5">
        {skills.map((s) => (
          <li key={s} className={cx("rounded-full border px-2.5 py-0.5 text-xs font-medium", SKILL_TONES[tone])}>
            {s}
          </li>
        ))}
      </ul>
    </div>
  );
}

function TextList({ title, items }: { title: string; items: string[] }) {
  if (items.length === 0) return null;
  return (
    <div>
      <h4 className="text-sm font-semibold text-ink">{title}</h4>
      <ul className="mt-1.5 list-disc space-y-1 pl-5 text-sm text-ink-muted">
        {items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </div>
  );
}

interface ScreeningResultCardProps {
  jobId: number;
  result: ScreeningResult;
  weights?: Record<string, number>;
  status?: ApplicationStatus;
  onStatusChange?: (status: ApplicationStatus) => void;
  statusUpdating?: boolean;
  onDownloadResume: () => void;
  downloading?: boolean;
}

/** One row of the ranked shortlist. */
export default function ScreeningResultCard({
  jobId,
  result,
  weights,
  status,
  onStatusChange,
  statusUpdating,
  onDownloadResume,
  downloading,
}: ScreeningResultCardProps) {
  const analysis = result.ai_status === "success" ? result.ai_analysis : null;
  const skills = result.skill_analysis;
  const experience = result.experience_analysis;
  const experienceLine =
    experience.candidate_years !== null && experience.required_years !== null
      ? `${experience.candidate_years} years of experience; the role asks for ${experience.required_years}.`
      : experience.note || "Years of experience couldn't be compared.";

  return (
    <li className="grid grid-cols-[2.5rem_1fr] gap-x-3 px-5 py-5 sm:grid-cols-[3rem_1fr] sm:gap-x-4">
      <p className="pt-0.5 text-right text-2xl font-semibold tabular-nums text-ink-subtle sm:text-3xl">
        <span className="sr-only">Rank </span>
        {result.rank}
      </p>

      <div className="min-w-0 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex min-w-0 flex-wrap items-center gap-2">
            <h3 className="text-lg font-semibold text-ink">{result.candidate_name}</h3>
            {analysis ? (
              <RecommendationBadge recommendation={analysis.recommendation} />
            ) : (
              <Badge tone="warning">No AI write-up</Badge>
            )}
          </div>
          {status && onStatusChange && (
            <ApplicationStatusSelect
              value={status}
              onChange={onStatusChange}
              candidateName={result.candidate_name}
              disabled={statusUpdating}
            />
          )}
        </div>

        <ScoreComposition
          overall={result.overall_score}
          parts={{ semantic: result.semantic_score, skills: result.skill_score, experience: result.experience_score }}
          weights={weights}
        />

        {analysis?.summary ? (
          <p className="max-w-prose text-sm leading-relaxed text-ink">{analysis.summary}</p>
        ) : (
          <p className="max-w-prose text-sm text-ink-muted">
            The AI write-up couldn&apos;t be generated{result.ai_error ? ` (${result.ai_error})` : ""}. The scores above come
            from the ranking itself and are unaffected.
          </p>
        )}

        <details className="group rounded-control border border-line">
          <summary className="flex cursor-pointer list-none items-center justify-between gap-2 px-3 py-2 text-sm font-semibold text-primary hover:bg-sunken/60 [&::-webkit-details-marker]:hidden">
            Skills, experience and interview questions
            <svg aria-hidden="true" viewBox="0 0 20 20" className="h-4 w-4 shrink-0 transition-transform group-open:rotate-180">
              <path d="M5 7.5l5 5 5-5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </summary>
          <div className="space-y-4 border-t border-line px-3 py-4">
            <SkillList title="Required skills they have" skills={skills.matched_required_skills} tone="matched" />
            <SkillList title="Required skills missing" skills={skills.missing_required_skills} tone="missing" />
            <SkillList title="Preferred skills they have" skills={skills.matched_preferred_skills} tone="matched" />
            <SkillList title="Other relevant skills" skills={skills.additional_skills} tone="extra" />
            <div>
              <h4 className="text-sm font-semibold text-ink">Experience</h4>
              <p className="mt-1 text-sm text-ink-muted">{experienceLine}</p>
              {analysis?.relevant_experience && <p className="mt-1 text-sm text-ink-muted">{analysis.relevant_experience}</p>}
            </div>
            {analysis && <TextList title="Why they match" items={analysis.match_reasons} />}
            {analysis && <TextList title="Strengths" items={analysis.strengths} />}
            {analysis && <TextList title="Concerns" items={analysis.concerns} />}
            {result.interview_questions && result.interview_questions.length > 0 && (
              <div>
                <h4 className="text-sm font-semibold text-ink">Suggested interview questions</h4>
                <ol className="mt-1.5 list-decimal space-y-1.5 pl-5 text-sm text-ink-muted">
                  {result.interview_questions.map((q) => (
                    <li key={q}>{q}</li>
                  ))}
                </ol>
              </div>
            )}
          </div>
        </details>

        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" size="sm" onClick={onDownloadResume} loading={downloading}>
            Open CV<span className="sr-only"> for {result.candidate_name}</span>
          </Button>
          <Link href={`/chat/${jobId}?candidateId=${result.candidate_id}`} className={buttonClasses("ghost", "sm")}>
            Ask about {result.candidate_name}
          </Link>
        </div>
      </div>
    </li>
  );
}
