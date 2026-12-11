import { useState } from "react";
import type { LanguageCode } from "./i18n";
import AdminLoginPage from "./pages/AdminLoginPage";
import ChatPage from "./pages/ChatPage";
import CostsPage from "./pages/CostsPage";
import LanguagePage from "./pages/LanguagePage";

// Older versions saved the language and conversation here. Nothing is stored anymore,
// so remove any leftover data from the browser.
try {
  localStorage.removeItem("uruguay-guide");
} catch {
  // storage unavailable (private mode): nothing to clean up
}

// Admin pages live on their own URLs; they are not linked from the public app.
const path = window.location.pathname.replace(/\/+$/, "");
const isAdminLogin = path === "/admin";
const isCostsControl = /^\/costs-control(\/|$)/.test(path);

// Every visit starts at the language picker with an empty conversation.
export default function App() {
  const [language, setLanguage] = useState<LanguageCode | null>(null);

  if (isAdminLogin) return <AdminLoginPage />;
  if (isCostsControl) return <CostsPage />;

  return language ? (
    <ChatPage language={language} onNewConversation={() => setLanguage(null)} />
  ) : (
    <LanguagePage onSelect={setLanguage} />
  );
}
