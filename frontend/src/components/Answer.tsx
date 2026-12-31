import { lazy, memo, Suspense } from "react";
import type { Source } from "../api/chat";
import type { Translations } from "../i18n";
import { ExternalLinkIcon, OfficialIcon } from "./Icons";

function PlainText({ content }: { content: string }) {
  return <p>{content}</p>;
}

// Markdown is a separate file: the language picker does not need it. If it cannot be
// downloaded, the answer is still readable as plain text.
const loadMarkdown = () => import("./Markdown").catch(() => ({ default: PlainText }));
const Markdown = lazy(loadMarkdown);
export const preloadMarkdown = () => void loadMarkdown();

interface Props {
  content: string;
  sources: Source[];
  text: Translations;
}

function Answer({ content, sources, text }: Props) {
  return (
    <article className="answer">
      <div className="prose">
        <Suspense fallback={<PlainText content={content} />}>
          <Markdown content={content} />
        </Suspense>
      </div>
      {sources.length > 0 && <SourceList sources={sources} text={text} />}
    </article>
  );
}

// memo: asking a new question must not parse every previous answer again.
export default memo(Answer);

function SourceList({ sources, text }: { sources: Source[]; text: Translations }) {
  return (
    <aside className="sources" aria-label={text.officialSources}>
      <p className="sources-title">
        <OfficialIcon />
        {text.officialSources}
      </p>
      <ul>
        {sources.map(({ url, title, retrieved_at }) => (
          <li key={url}>
            <a href={url} target="_blank" rel="noopener noreferrer">
              <span className="source-title">{title}</span>
              <span className="source-details">{hostOf(url)}</span>
              {retrieved_at && (
                <span className="source-details">
                  {text.retrievedOn.replace("{date}", formatUsDate(retrieved_at))}
                </span>
              )}
              <ExternalLinkIcon />
            </a>
          </li>
        ))}
      </ul>
    </aside>
  );
}

// "https://www.gub.uy/tramites" -> "gub.uy"
const hostOf = (url: string) => new URL(url).hostname.replace(/^www\./, "");

// "2026-11-05" -> "11/05/2026" (US format). Parsed by hand to avoid time zone shifts.
function formatUsDate(isoDate: string): string {
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(isoDate);
  if (!match) return isoDate;
  const [, year, month, day] = match;
  return `${month}/${day}/${year}`;
}
