"use client";

import { useState } from "react";
import { useParams, useSearchParams } from "next/navigation";
import ChatBox from "@/components/ChatBox";
import RequireRole from "@/components/RequireRole";
import { PageHeader } from "@/components/ui/PageHeader";
import { useJob, useLatestScreeningRun } from "@/hooks/queries";
import { errorMessage, sendChatMessage } from "@/services/api";
import type { ChatMessage } from "@/types/chat";

const SUGGESTIONS_SINGLE = [
  "Why is this candidate ranked here?",
  "Which required skills are missing?",
  "What should I probe in the interview?",
];

const SUGGESTIONS_COMPARE = [
  "Compare the top two candidates.",
  "Who has the strongest skill match?",
  "Which skills are missing across the shortlist?",
];

function ChatPage() {
  const params = useParams<{ jobId: string }>();
  const searchParams = useSearchParams();
  const jobId = Number(params.jobId);
  const candidateIdParam = searchParams.get("candidateId");
  const candidateId = candidateIdParam ? Number(candidateIdParam) : null;

  const { data: job } = useJob(jobId);
  const { data: run } = useLatestScreeningRun(jobId);
  const candidateName = candidateId ? run?.results.find((r) => r.candidate_id === candidateId)?.candidate_name : null;

  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isLoading, setIsLoading] = useState(false);

  async function handleSend(question: string) {
    setMessages((prev) => [...prev, { role: "user", content: question }]);
    setIsLoading(true);
    try {
      const response = await sendChatMessage({ job_id: jobId, candidate_id: candidateId, question });
      setMessages((prev) => [...prev, { role: "assistant", content: response.answer }]);
    } catch (err) {
      setMessages((prev) => [...prev, { role: "error", content: errorMessage(err) }]);
    } finally {
      setIsLoading(false);
    }
  }

  const subject = candidateId ? (candidateName ?? `candidate #${candidateId}`) : "the shortlist";

  return (
    <div className="mx-auto flex h-[calc(100dvh-10rem)] max-w-3xl flex-col">
      <PageHeader
        back={{ href: `/jobs/${jobId}/applications`, label: "Applicants" }}
        title={`Ask about ${subject}`}
        description={job ? job.title : undefined}
      />
      <ChatBox
        messages={messages}
        onSend={handleSend}
        isLoading={isLoading}
        suggestions={candidateId ? SUGGESTIONS_SINGLE : SUGGESTIONS_COMPARE}
        placeholder={candidateId ? `Ask about ${candidateName ?? "this candidate"}…` : "Ask about the shortlist…"}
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
