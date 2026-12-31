import { useEffect, useState } from "react";
import { flushSync } from "react-dom";
import type { LanguageCode } from "./i18n";
import { changeScreen } from "./motion";
import AdminLoginPage from "./pages/AdminLoginPage";
import ChatPage from "./pages/ChatPage";
import CostsPage from "./pages/CostsPage";
import DailyTablePage from "./pages/DailyTablePage";
import LanguagePage from "./pages/LanguagePage";

// Older versions saved the language and conversation here. Nothing is stored anymore,
// so remove any leftover data from the browser.
try {
  localStorage.removeItem("uruguay-guide");
} catch {
  // storage unavailable (private mode): nothing to clean up
}

const path = window.location.pathname.replace(/\/+$/, "");

export default function App() {
  // Admin pages live on their own URLs; they are not linked from the public app.
  if (path === "/admin") return <AdminLoginPage />;
  if (path === "/costs-control/daily") return <DailyTablePage />;
  if (path === "/costs-control" || path.startsWith("/costs-control/")) return <CostsPage />;
  return <Guide />;
}

// Every visit starts at the language picker with an empty conversation. A new conversation
// goes back to the picker, which then marks the language used until now.
function Guide() {
  const [language, setLanguage] = useState<LanguageCode | null>(null);
  const [chatting, setChatting] = useState(false);

  // Screen readers and the browser's translator need to know the language of the page.
  useEffect(() => {
    if (language) document.documentElement.lang = language;
  }, [language]);

  function startChat(selected: LanguageCode) {
    // Rendered first, so the card shows as selected while the screen changes.
    flushSync(() => setLanguage(selected));
    changeScreen(() => setChatting(true));
  }

  if (!language || !chatting) return <LanguagePage selected={language} onSelect={startChat} />;
  return <ChatPage language={language} onNewConversation={() => changeScreen(() => setChatting(false))} />;
}
