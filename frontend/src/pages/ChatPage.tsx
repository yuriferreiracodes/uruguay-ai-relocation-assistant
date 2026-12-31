import { useEffect, useRef, useState } from "react";
import { ChatError, type Message, sendChat } from "../api/chat";
import Answer, { preloadMarkdown } from "../components/Answer";
import BrandMark from "../components/BrandMark";
import Composer from "../components/Composer";
import { AlertIcon, InfoIcon, NewConversationIcon } from "../components/Icons";
import RamblaPhoto from "../components/RamblaPhoto";
import Thinking from "../components/Thinking";
import TopicList from "../components/TopicList";
import { getTranslations, type LanguageCode, type Translations } from "../i18n";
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

interface Failure {
  pending: PendingQuestion;
  message: string;
}

const NEXT_TOPICS = 2; // suggested after an answer

export default function ChatPage({ language, onNewConversation }: Props) {
  const text = getTranslations(language);
  const [messages, setMessages] = useState<Message[]>([]);
  const [unfinishedAnswer, setUnfinishedAnswer] = useState<Message | null>(null);
  const [loading, setLoading] = useState(false);
  const [failure, setFailure] = useState<Failure | null>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const lastQuestionRef = useRef<HTMLDivElement>(null);
  const bottomRef = useRef<HTMLDivElement>(null);
  // Same place and key while it is written and when it is done, so React keeps the element.
  const shownMessages = unfinishedAnswer ? [...messages, unfinishedAnswer] : messages;
  const lastQuestionIndex = shownMessages.map(({ role }) => role).lastIndexOf("user");
  const answerStarted = shownMessages.length > 0 && lastQuestionIndex < shownMessages.length - 1;
  const topicsNotAsked = text.topics.filter(
    ({ question }) => !messages.some(({ content }) => content === question),
  );

  useEffect(() => {
    preloadMarkdown();
    focusOnDesktop(inputRef.current);
  }, []);

  useEffect(() => {
    if (lastQuestionIndex < 0) return;
    if (answerStarted && !failure) {
      // Show the question and the start of the answer instead of the answer's end, so the
      // user doesn't have to scroll up to start reading. Only once: the text that follows,
      // and its end, must not move the page while the user reads.
      lastQuestionRef.current?.scrollIntoView({ behavior: scrollBehavior(), block: "start" });
    } else {
      bottomRef.current?.scrollIntoView({ behavior: scrollBehavior(), block: "end" });
    }
  }, [lastQuestionIndex, answerStarted, failure]);

  async function requestAnswer(pending: PendingQuestion) {
    setLoading(true);
    setFailure(null);
    setUnfinishedAnswer(null);
    try {
      const { question, history } = pending;
      const answer = await sendChat(language, question, history, setUnfinishedAnswer);
      setMessages((current) => [...current, answer]);
      setUnfinishedAnswer(null);
    } catch (error) {
      setFailure({ pending, message: failureMessage(error, text) });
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
        {/* aria-busy: screen readers wait for the whole answer instead of reading each piece. */}
        <div className="column conversation" aria-live="polite" aria-busy={loading}>
          {messages.length === 0 && (
            <section className="greeting">
              <h2>{text.greeting}</h2>
              <RamblaPhoto className="greeting-photo" sizes="18rem" />
              <TopicList label={text.suggested} topics={text.topics} onAsk={askQuestion} />
            </section>
          )}
          {shownMessages.map(({ role, content, sources }, index) =>
            role === "user" ? (
              <div key={index} className="question" ref={index === lastQuestionIndex ? lastQuestionRef : null}>
                <span className="visually-hidden">{text.you}: </span>
                {content}
              </div>
            ) : (
              <Answer key={index} content={content} sources={sources ?? NO_SOURCES} text={text} />
            ),
          )}
          {answerStarted && !loading && !failure && topicsNotAsked.length > 0 && (
            <section className="next-topics">
              <p className="muted">{text.suggested}</p>
              <TopicList
                label={text.suggested}
                topics={topicsNotAsked.slice(0, NEXT_TOPICS)}
                onAsk={askQuestion}
              />
            </section>
          )}
          {loading && !answerStarted && <Thinking text={text} />}
          {failure && (
            <div className="error" role="alert">
              <AlertIcon />
              <span>{failure.message}</span>
              <button className="btn" onClick={() => void requestAnswer(failure.pending)}>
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

function failureMessage(error: unknown, text: Translations): string {
  if (!navigator.onLine) return text.errorOffline;
  if (!(error instanceof ChatError)) return text.error;
  if (error.status === 429) return text.errorTooMany;
  if (error.status === 503 || error.status === 504) return text.errorUnavailable;
  return text.error;
}

// On a phone, focusing the field would open the keyboard over the conversation.
function focusOnDesktop(field: HTMLTextAreaElement | null) {
  if (window.matchMedia("(pointer: fine)").matches) field?.focus();
}
