// Run with Node's own test runner: npm test
import assert from "node:assert/strict";
import { test } from "node:test";
import { type AnswerEvent, readEvents } from "../src/api/events.ts";

const LINES = [
  { type: "start", category: "residency", sources: [] },
  { type: "text", text: "Cédula é " },
  { type: "text", text: "linha 1\nlinha 2" },
  { type: "end" },
] satisfies AnswerEvent[];
const BYTES = new TextEncoder().encode(LINES.map((line) => JSON.stringify(line) + "\n").join(""));

function streamOf(...chunks: Uint8Array[]): ReadableStream<Uint8Array> {
  return new ReadableStream({
    start(controller) {
      chunks.forEach((chunk) => controller.enqueue(chunk));
      controller.close();
    },
  });
}

async function readAll(body: ReadableStream<Uint8Array>): Promise<AnswerEvent[]> {
  const events: AnswerEvent[] = [];
  for await (const event of readEvents(body)) events.push(event);
  return events;
}

test("reads every event of one chunk", async () => {
  assert.deepEqual(await readAll(streamOf(BYTES)), LINES);
});

test("reads events cut at any byte, even inside an accent", async () => {
  const oneByOne = Array.from(BYTES, (_, index) => BYTES.slice(index, index + 1));
  assert.deepEqual(await readAll(streamOf(...oneByOne)), LINES);
});

test("a cut answer has no end event", async () => {
  const events = await readAll(streamOf(BYTES.slice(0, BYTES.length - 5)));
  assert.deepEqual(events, LINES.slice(0, -1));
});

test("gives the text before the stream finishes", async () => {
  let send!: ReadableStreamDefaultController<Uint8Array>;
  const events = readEvents(new ReadableStream({ start: (controller) => void (send = controller) }));
  send.enqueue(BYTES.slice(0, BYTES.indexOf(10) + 1)); // the first line; the stream stays open
  assert.deepEqual((await events.next()).value, LINES[0]);
});
