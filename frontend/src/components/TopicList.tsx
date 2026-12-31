import type { Translations } from "../i18n";
import { ArrowRightIcon } from "./Icons";

interface Props {
  label: string;
  topics: Translations["topics"];
  onAsk: (question: string) => void;
}

// An index of suggested questions. A click asks the question.
export default function TopicList({ label, topics, onAsk }: Props) {
  return (
    <ul className="topics" aria-label={label}>
      {topics.map((topic) => (
        <li key={topic.label}>
          <button className="topic" onClick={() => onAsk(topic.question)}>
            <span className="topic-label">{topic.label}</span>
            <span className="topic-question">{topic.question}</span>
            <ArrowRightIcon />
          </button>
        </li>
      ))}
    </ul>
  );
}
