import { type FormEvent, useEffect, useRef, useState } from "react";
import { type Message, sendChat } from "../api/chat";
import Flag from "../components/Flag";
import { InfoIcon, SendIcon } from "../components/Icons";
import MessageBubble from "../components/MessageBubble";
import { getTranslations, type LanguageCode } from "../i18n";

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
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [failedQuestion, setFailedQuestion] = useState<PendingQuestion | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const bottom = bottomRef.current;
    const lastMessage = messages[messages.length - 1];
    const answerArrived = lastMessage?.role === "assistant" && !loading && !failedQuestion;
    if (answerArrived) {
      // Show the question and the start of the answer instead of the answer's end, so the
      // user doesn't have to scroll up to start reading.
      // The answer bubble is right before the bottom marker, and the question right before it.
      const answerBubble = bottom?.previousElementSibling;
      const questionBubble = answerBubble?.previousElementSibling;
      questionBubble?.scrollIntoView({ behavior: "smooth", block: "start" });
    } else {
      bottom?.scrollIntoView({ behavior: "smooth" });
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

  function askQuestion(rawQuestion: string) {
    const question = rawQuestion.trim();
    if (!question || loading) return;
    setInput("");
    setMessages([...messages, { role: "user", content: question }]);
    void requestAnswer({ question, history: messages });
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    askQuestion(input);
  }

  return (
    <main className="card chat-page">
      <header className="chat-header">
        <div>
          <h1>
            {text.title} <Flag country="uy" className="flag title-flag" />
          </h1>
          <p className="muted">{text.tagline}</p>
        </div>
        <div className="header-actions">
          <button className="btn small" onClick={onNewConversation} disabled={loading}>
            {text.newConversation}
          </button>
        </div>
      </header>

      {messages.length === 0 && (
        <section className="chips-section">
          <p className="muted">{text.suggested}</p>
          <div className="chips">
            {text.chips.map(({ label, question }) => (
              <button key={label} className="btn chip" onClick={() => askQuestion(question)}>
                {label}
              </button>
            ))}
          </div>
        </section>
      )}

      <section className="messages" aria-live="polite">
        {messages.length === 0 && (
          <div className="bubble assistant">
            <p>{text.greeting}</p>
          </div>
        )}
        {messages.map((message, index) => (
          <MessageBubble key={index} message={message} text={text} />
        ))}
        {loading && (
          <div className="bubble assistant loading">
            {text.thinking}
            <span className="dots" aria-hidden="true">
              <span />
              <span />
              <span />
            </span>
          </div>
        )}
        {failedQuestion && (
          <div className="error" role="alert">
            {text.error}{" "}
            <button className="btn small" onClick={() => void requestAnswer(failedQuestion)}>
              {text.retry}
            </button>
          </div>
        )}
        <div ref={bottomRef} />
      </section>

      <form className="composer" onSubmit={handleSubmit}>
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={text.placeholder}
          maxLength={2000}
          aria-label={text.placeholder}
        />
        <button
          className="send-btn"
          type="submit"
          disabled={loading || !input.trim()}
          aria-label={text.send}
          title={text.send}
        >
          <SendIcon />
        </button>
      </form>
      <p className="disclaimer" role="note">
        <InfoIcon className="disclaimer-icon" />
        <span>
          <strong>{text.disclaimerLead}</strong> {text.disclaimer}
        </span>
      </p>
    </main>
  );
}
