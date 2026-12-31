import { useEffect, useRef, useState } from "react";
import { type Message, sendChat } from "../api/chat";
import Answer, { preloadMarkdown } from "../components/Answer";
import BrandMark from "../components/BrandMark";
import Composer from "../components/Composer";
import { AlertIcon, InfoIcon, NewConversationIcon } from "../components/Icons";
import TopicList from "../components/TopicList";
import { getTranslations, type LanguageCode } from "../i18n";
import { scrollBehavior } from "../motion";

interface Props {
  language: LanguageCode;
  onNewConversation: () => void; // leaves this page, so its messages go away with it
}

// A question and the conversation before it: all that is needed to send it, or to retry it.
interface PendingQuestion {
  question: string;
  history: Message[];
}

export default function ChatPage({ language, onNewConversation }: Props) {
  const text = getTranslations(language);
  const [messages, setMessages] = useState<Message[]>([]);
  const [loading, setLoading] = useState(false);
  const [failedQuestion, setFailedQuestion] = useState<PendingQuestion | null>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const lastQuestionRef = useRef<HTMLDivElement>(null);
  const bottomRef = useRef<HTMLDivElement>(null);
  const lastQuestionIndex = messages.map(({ role }) => role).lastIndexOf("user");

  useEffect(() => {
    preloadMarkdown();
    focusOnDesktop(inputRef.current);
  }, []);

  useEffect(() => {
    if (messages.length === 0) return;
    const answerArrived = messages[messages.length - 1].role === "assistant";
    if (answerArrived) {
      // Show the question and the start of the answer instead of the answer's end, so the
      // user doesn't have to scroll up to start reading.
      lastQuestionRef.current?.scrollIntoView({ behavior: scrollBehavior(), block: "start" });
    } else {
      bottomRef.current?.scrollIntoView({ behavior: scrollBehavior(), block: "end" });
    }
  }, [messages, loading, failedQuestion]);

  async function requestAnswer(pending: PendingQuestion) {
    setLoading(true);
    setFailedQuestion(null);
    try {
      const { answer, sources } = await sendChat(language, pending.question, pending.history);
      setMessages((current) => [...current, { role: "assistant", content: answer, sources }]);
    } catch {
      setFailedQuestion(pending);
    } finally {
      setLoading(false);
    }
  }

  function askQuestion(question: string) {
    if (loading) return;
    setMessages([...messages, { role: "user", content: question }]);
    void requestAnswer({ question, history: messages });
    focusOnDesktop(inputRef.current);
  }

  return (
    <div className="chat">
      <header className="chat-header">
        <div className="column">
          <h1 className="brand">
            <BrandMark />
            {text.title}
          </h1>
          <button className="btn new-conversation" onClick={onNewConversation} disabled={loading}>
            <NewConversationIcon />
            <span>{text.newConversation}</span>
          </button>
        </div>
      </header>

      <main className="chat-scroll">
        <div className="column conversation" aria-live="polite">
          {messages.length === 0 && <TopicList text={text} onAsk={askQuestion} />}
          {messages.map(({ role, content, sources }, index) =>
            role === "user" ? (
              <div key={index} className="question" ref={index === lastQuestionIndex ? lastQuestionRef : null}>
                <span className="visually-hidden">{text.you}: </span>
                {content}
              </div>
            ) : (
              <Answer key={index} content={content} sources={sources ?? NO_SOURCES} text={text} />
            ),
          )}
          {loading && (
            <p className="thinking">
              <span className="sunrise" aria-hidden="true" />
              {text.thinking}
            </p>
          )}
          {failedQuestion && (
            <div className="error" role="alert">
              <AlertIcon />
              {text.error}
              <button className="btn" onClick={() => void requestAnswer(failedQuestion)}>
                {text.retry}
              </button>
            </div>
          )}
          <div ref={bottomRef} />
        </div>
      </main>

      <footer className="chat-footer">
        <div className="column">
          <Composer text={text} busy={loading} inputRef={inputRef} onAsk={askQuestion} />
          <p className="disclaimer" role="note">
            <InfoIcon />
            <span>
              <strong>{text.disclaimerLead}</strong> {text.disclaimer}
            </span>
          </p>
        </div>
      </footer>
    </div>
  );
}

// One shared array, so that memo sees the same prop on every render.
const NO_SOURCES: never[] = [];

// On a phone, focusing the field would open the keyboard over the conversation.
function focusOnDesktop(field: HTMLTextAreaElement | null) {
  if (window.matchMedia("(pointer: fine)").matches) field?.focus();
}
