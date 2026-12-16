"use client";

import { useEffect, useId, useRef, useState } from "react";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Field";
import { cx } from "@/lib/cx";
import type { ChatMessage } from "@/types/chat";

interface ChatBoxProps {
  messages: ChatMessage[];
  onSend: (question: string) => void;
  isLoading: boolean;
  suggestions?: string[];
  placeholder?: string;
}

export default function ChatBox({ messages, onSend, isLoading, suggestions = [], placeholder }: ChatBoxProps) {
  const [input, setInput] = useState("");
  const bottomRef = useRef<HTMLDivElement>(null);
  const inputId = useId();

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [messages, isLoading]);

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = input.trim();
    if (!trimmed || isLoading) return;
    onSend(trimmed);
    setInput("");
  }

  return (
    <div className="flex min-h-0 flex-1 flex-col rounded-panel border border-line bg-surface">
      {/* role="log" announces new answers to screen readers as they arrive. */}
      <div role="log" aria-live="polite" aria-label="Conversation" className="flex-1 space-y-4 overflow-y-auto p-4 sm:p-5">
        {messages.length === 0 && (
          <p className="py-8 text-center text-sm text-ink-muted">
            Answers are based only on this job and its screening results.
          </p>
        )}
        {messages.map((message, index) => (
          <div key={index} className={cx("flex", message.role === "user" ? "justify-end" : "justify-start")}>
            <div
              className={cx(
                "max-w-[85%] whitespace-pre-wrap rounded-panel px-4 py-2.5 text-sm leading-relaxed",
                message.role === "user" && "bg-primary text-white",
                message.role === "assistant" && "bg-sunken text-ink",
                message.role === "error" && "border border-danger/25 bg-danger-soft text-danger"
              )}
            >
              <span className="sr-only">{message.role === "user" ? "You: " : message.role === "error" ? "Error: " : "Assistant: "}</span>
              {message.content}
            </div>
          </div>
        ))}
        {isLoading && (
          <div className="flex justify-start">
            <div className="flex items-center gap-1.5 rounded-panel bg-sunken px-4 py-3">
              <span className="sr-only">The assistant is answering…</span>
              {[0, 1, 2].map((i) => (
                <span
                  key={i}
                  aria-hidden="true"
                  className="h-1.5 w-1.5 animate-bounce rounded-full bg-ink-subtle"
                  style={{ animationDelay: `${i * 0.15}s` }}
                />
              ))}
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {suggestions.length > 0 && messages.length === 0 && (
        <div className="flex flex-wrap gap-2 border-t border-line px-4 py-3">
          {suggestions.map((suggestion) => (
            <button
              key={suggestion}
              type="button"
              disabled={isLoading}
              onClick={() => onSend(suggestion)}
              className="rounded-full border border-line-strong px-3 py-1 text-xs font-medium text-ink-muted hover:border-primary hover:text-primary disabled:opacity-50"
            >
              {suggestion}
            </button>
          ))}
        </div>
      )}

      <form onSubmit={handleSubmit} className="flex gap-2 border-t border-line p-3">
        <label htmlFor={inputId} className="sr-only">
          Your question
        </label>
        <Input
          id={inputId}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={placeholder ?? "Ask a question…"}
          disabled={isLoading}
          maxLength={2000}
          className="flex-1"
        />
        <Button type="submit" disabled={isLoading || !input.trim()}>
          Send
        </Button>
      </form>
    </div>
  );
}
