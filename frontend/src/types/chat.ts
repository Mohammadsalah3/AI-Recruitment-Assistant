export interface ChatRequest {
  job_id: number;
  candidate_id?: number | null;
  question: string;
}

export interface ChatResponse {
  answer: string;
}

export interface ChatMessage {
  role: "user" | "assistant" | "error";
  content: string;
}
