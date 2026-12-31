import { useState } from "react";
import BrandMark from "../components/BrandMark";
import Flag from "../components/Flag";
import { ArrowRightIcon, CheckIcon } from "../components/Icons";
import RamblaPhoto from "../components/RamblaPhoto";
import { detectLanguage, getTranslations, LANGUAGES, type LanguageCode } from "../i18n";

interface Props {
  selected: LanguageCode | null; // the language of the conversation just left, if any
  onSelect: (language: LanguageCode) => void;
}

export default function LanguagePage({ selected, onSelect }: Props) {
  const [initialLanguage] = useState(detectLanguage);
  // The card under the pointer or the focus: the page greets in that language.
  const [previewed, setPreviewed] = useState<LanguageCode | null>(null);
  const shown = previewed ?? selected ?? initialLanguage;
  const text = getTranslations(shown);

  return (
    <main className="welcome">
      <div className="welcome-content">
        <p className="brand">
          <BrandMark />
          {text.title}
        </p>

        {/* All the translations share one grid cell, so changing the language never moves the page. */}
        <h1 className="welcome-title">
          {LANGUAGES.map(({ code }) => (
            <span key={code} lang={code} className={code === shown ? "shown" : undefined}>
              {getTranslations(code).tagline}
            </span>
          ))}
        </h1>

        <section className="welcome-languages">
          <h2 lang={shown}>{text.chooseLanguage}</h2>
          <div className="language-grid" onPointerLeave={() => setPreviewed(null)}>
            {LANGUAGES.map(({ code, name, flag }) => (
              <button
                key={code}
                className="language-card"
                lang={code}
                aria-current={code === selected ? "true" : undefined}
                onClick={() => onSelect(code)}
                onPointerEnter={() => setPreviewed(code)}
                onFocus={() => setPreviewed(code)}
                onBlur={() => setPreviewed(null)}
              >
                <Flag country={flag} />
                <span>{name}</span>
                {code === selected ? <CheckIcon /> : <ArrowRightIcon />}
              </button>
            ))}
          </div>
        </section>
      </div>
      <RamblaPhoto className="welcome-photo" sizes="(min-width: 720px) 60vw, 100vw" />
    </main>
  );
}
