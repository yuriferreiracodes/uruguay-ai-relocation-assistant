import type { ReactNode } from "react";
import type { Message } from "../api/chat";
import type { Translations } from "../i18n";

interface Props {
  message: Message;
  text: Translations;
}

// **bold** or [label](http(s)://url). Only http(s) links, so "javascript:" URLs never render.
const BOLD_OR_LINK = /\*\*(.+?)\*\*|\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/gs;

// Turns **bold** and [links](url) into React elements without using innerHTML.
function renderInline(content: string, keyPrefix = ""): ReactNode[] {
  const nodes: ReactNode[] = [];
  let plainTextStart = 0;
  for (const match of content.matchAll(BOLD_OR_LINK)) {
    const [markup, bold, label, url] = match;
    const start = match.index;
    const key = `${keyPrefix}${start}`;
    if (start > plainTextStart) nodes.push(content.slice(plainTextStart, start));
    if (bold !== undefined) {
      nodes.push(<strong key={key}>{renderInline(bold, `${key}-`)}</strong>);
    } else {
      nodes.push(
        <a key={key} href={url} target="_blank" rel="noopener noreferrer">
          {label}
        </a>,
      );
    }
    plainTextStart = start + markup.length;
  }
  if (plainTextStart < content.length) nodes.push(content.slice(plainTextStart));
  return nodes;
}

// "2026-11-05" -> "11/05/2026" (US format). Parsed by hand to avoid time zone shifts.
function formatUsDate(isoDate: string): string {
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(isoDate);
  if (!match) return isoDate;
  const [, year, month, day] = match;
  return `${month}/${day}/${year}`;
}

export default function MessageBubble({ message, text }: Props) {
  return (
    <div className={`bubble ${message.role}`}>
      {/* Blank lines split the answer into paragraphs, spaced by CSS instead of an empty line. */}
      {message.content.split(/\n\s*\n/).map((paragraph, i) => (
        <p key={i}>{renderInline(paragraph.trim())}</p>
      ))}
      {message.sources && message.sources.length > 0 && (
        <div className="sources">
          <strong>{text.officialSources}</strong>
          <ul>
            {message.sources.map((source) => (
              <li key={source.url}>
                <a href={source.url} target="_blank" rel="noopener noreferrer">
                  {source.title}
                </a>
                {source.retrieved_at && (
                  <span className="muted">
                    {" "}
                    · {text.retrievedOn.replace("{date}", formatUsDate(source.retrieved_at))}
                  </span>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
