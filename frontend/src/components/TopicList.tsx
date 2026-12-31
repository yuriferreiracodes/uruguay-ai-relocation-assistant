import type { Translations } from "../i18n";
import { ArrowRightIcon } from "./Icons";

interface Props {
  text: Translations;
  onAsk: (question: string) => void;
}

// What an empty conversation shows: a greeting and an index of questions to start from.
export default function TopicList({ text, onAsk }: Props) {
  return (
    <section className="topics">
      <h2>{text.greeting}</h2>
      <ul aria-label={text.suggested}>
        {text.topics.map(({ label, question }) => (
          <li key={label}>
            <button className="topic" onClick={() => onAsk(question)}>
              <span className="topic-label">{label}</span>
              <span className="topic-question">{question}</span>
              <ArrowRightIcon />
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
