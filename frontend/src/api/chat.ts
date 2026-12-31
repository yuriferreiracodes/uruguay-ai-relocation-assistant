import type { LanguageCode } from "../i18n";
import { readEvents, type Source } from "./events";

export type { Source };

export type Role = "user" | "assistant";

export interface Message {
  role: Role;
  content: string;
  sources?: Source[];
}

export class ChatError extends Error {
  constructor(public status: number) {
    super(`HTTP ${status}`);
  }
}

const HISTORY_LIMIT = 6;
const UPDATE_MS = 100; // Markdown is parsed again on every update, so not on every word
const CUT_ANSWER = 503; // the connection worked, but the assistant stopped in the middle

// Asks a question. `onUpdate` gets the answer so far while it is being written; the promise
// gives the whole answer, or fails if it was cut.
export async function sendChat(
  language: LanguageCode,
  message: string,
  history: Message[],
  onUpdate: (answer: Message) => void,
): Promise<Message> {
  const response = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      language,
      message,
      history: history.slice(-HISTORY_LIMIT).map(({ role, content }) => ({ role, content })),
    }),
  });
  if (!response.ok || !response.body) throw new ChatError(response.status);

  let answer: Message = { role: "assistant", content: "" };
  let lastUpdate = -Infinity;
  for await (const event of readEvents(response.body)) {
    if (event.type === "end") return answer;
    if (event.type === "start") {
      answer = { ...answer, sources: event.sources };
      continue;
    }
    answer = { ...answer, content: answer.content + event.text };
    if (performance.now() - lastUpdate >= UPDATE_MS) {
      lastUpdate = performance.now();
      onUpdate(answer);
    }
  }
  throw new ChatError(CUT_ANSWER);
}
