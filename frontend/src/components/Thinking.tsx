import { useEffect, useState } from "react";
import type { Translations } from "../i18n";

const LONG_WAIT_MS = 7000;

// Takes the place of the answer until it arrives. After a while it says that all is well.
export default function Thinking({ text }: { text: Translations }) {
  const [longWait, setLongWait] = useState(false);

  useEffect(() => {
    const timer = setTimeout(() => setLongWait(true), LONG_WAIT_MS);
    return () => clearTimeout(timer);
  }, []);

  return (
    <p className="thinking">
      <span className="sunrise" aria-hidden="true" />
      {longWait ? text.stillThinking : text.thinking}
    </p>
  );
}
