import { type FormEvent, useEffect, useState } from "react";
import { AdminError, fetchSession, login } from "../api/admin";

const PANEL = "/costs-control";

function message(e: unknown): string {
  if (!(e instanceof AdminError)) return "Could not sign in. Check your connection.";
  if (e.status === 401) return "Invalid email or password.";
  if (e.status === 404) return "Admin sign-in is not available (no database configured).";
  if (e.status === 429) return "Too many attempts. Wait a minute and try again.";
  return "Could not sign in. Try again in a moment.";
}

export default function AdminLoginPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // Already signed in: skip the form.
  useEffect(() => {
    fetchSession().then(
      () => window.location.replace(PANEL),
      () => undefined,
    );
  }, []);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await login(email.trim(), password);
      window.location.assign(PANEL);
    } catch (err) {
      setError(message(err));
      setPassword("");
      setBusy(false);
    }
  }

  return (
    <main className="card costs-page costs-login">
      <h1>Admin</h1>
      <p className="muted">Sign in to see usage and costs.</p>
      <form className="login-form" onSubmit={(e) => void submit(e)}>
        <label>
          Email
          <input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            autoComplete="username"
            required
          />
        </label>
        <label>
          Password
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete="current-password"
            required
          />
        </label>
        <button className="btn" type="submit" disabled={busy || !email.trim() || !password}>
          {busy ? "Signing in…" : "Sign in"}
        </button>
      </form>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
    </main>
  );
}
