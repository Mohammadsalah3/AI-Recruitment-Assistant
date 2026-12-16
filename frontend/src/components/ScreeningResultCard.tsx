"use client";

import { useState } from "react";
import Link from "next/link";
import ScoreBadge from "./ScoreBadge";
import RecommendationBadge from "./RecommendationBadge";
import type { ScreeningResult } from "@/types/screening";

interface ScreeningResultCardProps {
  jobId: number;
  result: ScreeningResult;
  onDownloadResume: () => void;
  downloading?: boolean;
}

type SkillTone = "matched" | "missing" | "extra";

const SKILL_TONE_STYLES: Record<SkillTone, string> = {
  matched: "bg-emerald-50 text-emerald-700 border-emerald-200",
  missing: "bg-rose-50 text-rose-700 border-rose-200",
  extra: "bg-gray-50 text-gray-600 border-gray-200",
};

function SkillPill({ skill, tone }: { skill: string; tone: SkillTone }) {
  const styles = SKILL_TONE_STYLES;
  return (
    <span className={`inline-block rounded-full border px-2.5 py-0.5 text-xs font-medium ${styles[tone]}`}>
      {skill}
    </span>
  );
}

export default function ScreeningResultCard({ jobId, result, onDownloadResume, downloading }: ScreeningResultCardProps) {
  const [showBreakdown, setShowBreakdown] = useState(false);
  const [showQuestions, setShowQuestions] = useState(false);

  const analysis = result.ai_analysis;
  const skills = result.skill_analysis;
  const experience = result.experience_analysis;

  return (
    <div className="flex flex-col gap-4 rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-center gap-3">
          <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-indigo-600 text-sm font-semibold text-white">
            #{result.rank}
          </span>
          <div>
            <h3 className="font-semibold text-gray-900">{result.candidate_name}</h3>
            <p className="text-sm text-gray-500">Overall match {Math.round(result.overall_score)}%</p>
          </div>
        </div>
        {result.ai_status === "success" ? (
          <RecommendationBadge recommendation={analysis?.recommendation ?? null} />
        ) : (
          <span className="inline-flex items-center whitespace-nowrap rounded-full border border-amber-200 bg-amber-50 px-3 py-1 text-xs font-medium text-amber-700">
            AI analysis unavailable
          </span>
        )}
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <ScoreBadge label="Semantic" value={result.semantic_score} />
        <ScoreBadge label="Skills" value={result.skill_score} />
        <ScoreBadge label="Experience" value={result.experience_score} />
      </div>

      {result.ai_status === "success" && analysis ? (
        <>
          {analysis.summary && <p className="text-sm text-gray-700">{analysis.summary}</p>}

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-gray-500">Strengths</p>
              {analysis.strengths.length > 0 ? (
                <ul className="space-y-1 text-sm text-gray-700">
                  {analysis.strengths.map((s) => (
                    <li key={s} className="flex items-center gap-1.5">
                      <span className="h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-500" />
                      {s}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm text-gray-400">—</p>
              )}
            </div>
            <div>
              <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-gray-500">Missing Skills</p>
              {analysis.missing_skills.length > 0 ? (
                <ul className="space-y-1 text-sm text-gray-700">
                  {analysis.missing_skills.map((s) => (
                    <li key={s} className="flex items-center gap-1.5">
                      <span className="h-1.5 w-1.5 shrink-0 rounded-full bg-rose-500" />
                      {s}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm text-gray-400">—</p>
              )}
            </div>
          </div>

          {analysis.concerns.length > 0 && (
            <div>
              <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-gray-500">Potential Concerns</p>
              <ul className="space-y-1 text-sm text-gray-700">
                {analysis.concerns.map((c) => (
                  <li key={c} className="flex items-center gap-1.5">
                    <span className="h-1.5 w-1.5 shrink-0 rounded-full bg-amber-500" />
                    {c}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </>
      ) : (
        <p className="text-sm text-gray-500">
          The AI hiring analysis could not be generated for this candidate{result.ai_error ? `: ${result.ai_error}` : "."}
          {" "}Scores above were still computed by the ranking engine.
        </p>
      )}

      <div className="border-t border-gray-100 pt-3">
        <button
          type="button"
          onClick={() => setShowBreakdown((v) => !v)}
          className="text-sm font-medium text-indigo-600 hover:underline"
        >
          {showBreakdown ? "Hide" : "Show"} score breakdown
        </button>
        {showBreakdown && (
          <div className="mt-3 space-y-3 text-sm">
            <div>
              <p className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-gray-500">Required skills</p>
              <div className="flex flex-wrap gap-1.5">
                {skills.matched_required_skills.map((s) => (
                  <SkillPill key={`mr-${s}`} skill={s} tone="matched" />
                ))}
                {skills.missing_required_skills.map((s) => (
                  <SkillPill key={`missing-${s}`} skill={s} tone="missing" />
                ))}
                {skills.matched_required_skills.length === 0 && skills.missing_required_skills.length === 0 && (
                  <span className="text-gray-400">No required skills specified.</span>
                )}
              </div>
            </div>
            {skills.matched_preferred_skills.length > 0 && (
              <div>
                <p className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-gray-500">
                  Matched preferred skills
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {skills.matched_preferred_skills.map((s) => (
                    <SkillPill key={`mp-${s}`} skill={s} tone="matched" />
                  ))}
                </div>
              </div>
            )}
            {skills.additional_skills.length > 0 && (
              <div>
                <p className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-gray-500">
                  Additional relevant skills
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {skills.additional_skills.map((s) => (
                    <SkillPill key={`extra-${s}`} skill={s} tone="extra" />
                  ))}
                </div>
              </div>
            )}
            <div>
              <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-gray-500">Experience</p>
              <p className="text-gray-700">
                {experience.candidate_years !== null && experience.required_years !== null
                  ? `${experience.candidate_years} years vs. ${experience.required_years} years required`
                  : experience.note || "Could not compare years of experience."}
              </p>
              {analysis?.relevant_experience && <p className="mt-1 text-gray-700">{analysis.relevant_experience}</p>}
            </div>
            {analysis && analysis.match_reasons.length > 0 && (
              <div>
                <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-gray-500">Why this candidate matches</p>
                <ul className="list-disc space-y-1 pl-5 text-gray-700">
                  {analysis.match_reasons.map((r) => (
                    <li key={r}>{r}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
      </div>

      {result.interview_questions && result.interview_questions.length > 0 && (
        <div className="border-t border-gray-100 pt-3">
          <button
            type="button"
            onClick={() => setShowQuestions((v) => !v)}
            className="text-sm font-medium text-indigo-600 hover:underline"
          >
            {showQuestions ? "Hide" : "Show"} suggested interview questions ({result.interview_questions.length})
          </button>
          {showQuestions && (
            <ol className="mt-3 list-decimal space-y-2 pl-5 text-sm text-gray-700">
              {result.interview_questions.map((q) => (
                <li key={q}>{q}</li>
              ))}
            </ol>
          )}
        </div>
      )}

      <div className="flex gap-2 pt-2">
        <button
          type="button"
          onClick={onDownloadResume}
          disabled={downloading}
          className="rounded-lg border border-gray-300 px-3 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50 disabled:opacity-60"
        >
          {downloading ? "Downloading..." : "View CV"}
        </button>
        <Link
          href={`/chat/${jobId}?candidateId=${result.candidate_id}`}
          className="rounded-lg bg-indigo-600 px-3 py-2 text-sm font-medium text-white hover:bg-indigo-700"
        >
          Ask AI about {result.candidate_name}
        </Link>
      </div>
    </div>
  );
}
