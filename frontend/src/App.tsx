import { useState } from "react";
import type { LanguageCode } from "./i18n";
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

// Every visit starts at the language picker with an empty conversation.
export default function App() {
  const [language, setLanguage] = useState<LanguageCode | null>(null);

  // Admin pages live on their own URLs; they are not linked from the public app.
  if (path === "/admin") return <AdminLoginPage />;
  if (path === "/costs-control/daily") return <DailyTablePage />;
  if (path === "/costs-control" || path.startsWith("/costs-control/")) return <CostsPage />;

  if (!language) return <LanguagePage onSelect={setLanguage} />;
  return <ChatPage language={language} onNewConversation={() => setLanguage(null)} />;
}
