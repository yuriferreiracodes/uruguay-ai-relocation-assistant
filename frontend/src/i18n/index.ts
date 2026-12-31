import type { Country } from "../components/Flag";
import de from "./de.json";
import en from "./en.json";
import es from "./es.json";
import fr from "./fr.json";
import it from "./it.json";
import ptBR from "./pt-BR.json";

// The frontend's one list of languages: LanguageCode comes from it, and `translations`
// must then have exactly these keys. It must match LanguageCode in
// backend/app/schemas/chat.py: backend/tests/unit/test_languages.py checks it.
export const LANGUAGES = [
  { code: "pt-BR", name: "Português", flag: "br" },
  { code: "es", name: "Español", flag: "es" },
  { code: "en", name: "English", flag: "gb" },
  { code: "fr", name: "Français", flag: "fr" },
  { code: "de", name: "Deutsch", flag: "de" },
  { code: "it", name: "Italiano", flag: "it" },
] as const satisfies readonly { code: string; name: string; flag: Country }[];

export type LanguageCode = (typeof LANGUAGES)[number]["code"];
export type Translations = typeof en;

const translations: Record<LanguageCode, Translations> = {
  "pt-BR": ptBR,
  es,
  en,
  fr,
  de,
  it,
};

export const getTranslations = (language: LanguageCode): Translations => translations[language];

// The first browser language that the app has, or English.
export function detectLanguage(): LanguageCode {
  for (const preferred of navigator.languages) {
    const match = LANGUAGES.find(({ code }) => baseOf(code) === baseOf(preferred));
    if (match) return match.code;
  }
  return "en";
}

// "pt-BR" -> "pt"
const baseOf = (tag: string) => tag.split("-")[0].toLowerCase();
