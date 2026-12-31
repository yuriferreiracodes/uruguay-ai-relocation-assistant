import type { LanguageCode } from "../i18n";

export type Role = "user" | "assistant";

export interface Source {
  title: string;
  url: string;
  retrieved_at?: string | null;
}

export interface Message {
  role: Role;
  content: string;
  sources?: Source[];
}

interface ChatResponse {
  answer: string;
  sources: Source[];
  category: string;
}

export class ChatError extends Error {
  constructor(public status: number) {
    super(`HTTP ${status}`);
  }
}

const HISTORY_LIMIT = 6;

export async function sendChat(
  language: LanguageCode,
  message: string,
  history: Message[],
): Promise<ChatResponse> {
  const response = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      language,
      message,
      history: history.slice(-HISTORY_LIMIT).map(({ role, content }) => ({ role, content })),
    }),
  });
  if (!response.ok) throw new ChatError(response.status);
  return (await response.json()) as ChatResponse;
}
