import { type FormEvent, type KeyboardEvent, type RefObject, useLayoutEffect, useState } from "react";
import type { Translations } from "../i18n";
import { SendIcon } from "./Icons";

const MAX_QUESTION_LENGTH = 2000; // the API's limit

interface Props {
  text: Translations;
  busy: boolean; // an answer is on its way: typing is fine, sending is not
  inputRef: RefObject<HTMLTextAreaElement>;
  onAsk: (question: string) => void;
}

export default function Composer({ text, busy, inputRef, onAsk }: Props) {
  const [question, setQuestion] = useState("");
  const canSend = !busy && question.trim() !== "";

  // The field grows with its text, up to the max-height in CSS, and then scrolls.
  useLayoutEffect(() => {
    const field = inputRef.current;
    if (!field) return;
    field.style.height = "auto";
    field.style.height = `${field.scrollHeight}px`;
  }, [question, inputRef]);

  function send() {
    if (!canSend) return;
    onAsk(question.trim());
    setQuestion("");
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    send();
  }

  // Enter sends and Shift+Enter breaks the line. While composing (Japanese, accents on some
  // keyboards), Enter only confirms the text.
  function handleKeyDown(event: KeyboardEvent) {
    if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return;
    event.preventDefault();
    send();
  }

  return (
    <form className="composer" onSubmit={handleSubmit}>
      <textarea
        ref={inputRef}
        value={question}
        onChange={(e) => setQuestion(e.target.value)}
        onKeyDown={handleKeyDown}
        placeholder={text.placeholder}
        aria-label={text.placeholder}
        maxLength={MAX_QUESTION_LENGTH}
        rows={1}
        enterKeyHint="send"
      />
      <button className="send" type="submit" disabled={!canSend} aria-label={text.send} title={text.send}>
        <SendIcon />
      </button>
    </form>
  );
}
