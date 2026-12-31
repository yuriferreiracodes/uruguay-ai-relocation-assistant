import type { ReactNode } from "react";
import ReactMarkdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";

const PLUGINS = [remarkGfm];
// An image in an answer would call a server the user did not choose.
const DISALLOWED = ["img"];

const COMPONENTS: Components = {
  // The page already has its h1.
  h1: "h2",
  a: ({ href, children }) => <SafeLink href={href}>{children}</SafeLink>,
  // Paragraphs keep their line breaks in CSS (white-space), so <br> would double them.
  br: () => null,
  // Wide tables scroll inside the answer instead of stretching the page.
  table: ({ children }) => (
    <div className="table-scroll" tabIndex={0}>
      <table>{children}</table>
    </div>
  ),
};

// Only web links: anything else ("mailto:", "javascript:", relative paths) stays as text.
function SafeLink({ href, children }: { href?: string; children?: ReactNode }) {
  if (!href || !/^https?:\/\//.test(href)) return <>{children}</>;
  return (
    <a href={href} target="_blank" rel="noopener noreferrer">
      {children}
    </a>
  );
}

// react-markdown builds React elements and shows raw HTML as text, so an answer cannot inject any.
export default function Markdown({ content }: { content: string }) {
  return (
    <ReactMarkdown remarkPlugins={PLUGINS} disallowedElements={DISALLOWED} components={COMPONENTS}>
      {content}
    </ReactMarkdown>
  );
}
