import Flag from "../components/Flag";
import { getTranslations, LANGUAGES, type LanguageCode } from "../i18n";

interface Props {
  onSelect: (language: LanguageCode) => void;
}

export default function LanguagePage({ onSelect }: Props) {
  const text = getTranslations("en");
  return (
    <main className="card language-page">
      <h1>
        {text.title} <Flag country="uy" className="flag title-flag" />
      </h1>
      <p className="muted">{text.tagline}</p>
      <h2>{text.chooseLanguage}</h2>
      <div className="language-grid">
        {LANGUAGES.map(({ code, name, flag }) => (
          <button key={code} className="btn language-btn" onClick={() => onSelect(code)}>
            <Flag country={flag} /> {name}
          </button>
        ))}
      </div>
    </main>
  );
}
