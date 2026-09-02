"use client";

import { useEffect, useState } from "react";
import { useParams, useSearchParams } from "next/navigation";
import ChatBox from "@/components/ChatBox";
import RequireRole from "@/components/RequireRole";
import { ApiError, getJobResults, sendChatMessage } from "@/services/api";
import type { ChatMessage } from "@/types/chat";
import type { CandidateResult } from "@/types/results";

const SUGGESTIONS_SINGLE = [
  "Why is this candidate ranked first?",
  "What skills are missing?",
  "Should I interview this candidate?",
];

const SUGGESTIONS_COMPARE = [
  "Compare the top two candidates.",
  "Which candidate has the strongest skill match?",
  "What skills are missing across candidates?",
];

function ChatPage() {
  const params = useParams<{ jobId: string }>();
  const searchParams = useSearchParams();
  const jobId = Number(params.jobId);
  const candidateIdParam = searchParams.get("candidateId");
  const candidateId = candidateIdParam ? Number(candidateIdParam) : null;

  const [jobTitle, setJobTitle] = useState<string | null>(null);
  const [candidate, setCandidate] = useState<CandidateResult | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isLoading, setIsLoading] = useState(false);

  useEffect(() => {
    getJobResults(jobId)
      .then((response) => {
        setJobTitle(response.job_title);
        if (candidateId) {
          setCandidate(response.candidates.find((c) => c.candidate_id === candidateId) ?? null);
        }
      })
      .catch(() => {
        // Non-fatal: the chat still works without the header context.
      });
  }, [jobId, candidateId]);

  async function handleSend(question: string) {
    setMessages((prev) => [...prev, { role: "user", content: question }]);
    setIsLoading(true);
    try {
      const response = await sendChatMessage({ job_id: jobId, candidate_id: candidateId, question });
      setMessages((prev) => [...prev, { role: "assistant", content: response.answer }]);
    } catch (err) {
      const message = err instanceof ApiError ? err.message : "Something went wrong. Please try again.";
      setMessages((prev) => [...prev, { role: "error", content: message }]);
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <div className="flex h-[calc(100vh-11rem)] flex-col">
      <div className="mb-4">
        <h1 className="text-xl font-semibold text-gray-900">Ask AI</h1>
        <p className="text-sm text-gray-500">
          {jobTitle ?? `Job #${jobId}`}
          {candidateId ? ` — ${candidate?.name ?? `Candidate #${candidateId}`}` : " — All candidates"}
        </p>
      </div>
      <ChatBox
        messages={messages}
        onSend={handleSend}
        isLoading={isLoading}
        suggestions={candidateId ? SUGGESTIONS_SINGLE : SUGGESTIONS_COMPARE}
      />
    </div>
  );
}

export default function Page() {
  return (
    <RequireRole role="hr">
      <ChatPage />
    </RequireRole>
  );
}
