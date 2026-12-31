// The answer arrives as one JSON object per line: a start, the text in pieces, and an end.
// Same shapes as AnswerEvent in backend/app/schemas/chat.py.

export interface Source {
  title: string;
  url: string;
  retrieved_at?: string | null;
}

export type AnswerEvent =
  | { type: "start"; category: string; sources: Source[] }
  | { type: "text"; text: string }
  | { type: "end" };

// Yields each event as soon as its line is complete: the network can cut a line, or even a
// letter with an accent, in two.
export async function* readEvents(body: ReadableStream<Uint8Array>): AsyncGenerator<AnswerEvent> {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let unfinishedLine = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) return;
    const lines = (unfinishedLine + decoder.decode(value, { stream: true })).split("\n");
    unfinishedLine = lines.pop() ?? "";
    for (const line of lines) yield JSON.parse(line) as AnswerEvent;
  }
}
