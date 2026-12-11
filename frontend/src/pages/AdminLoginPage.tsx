import { type FormEvent, useEffect, useId, useState } from "react";
import { AdminError, fetchSession, login } from "../api/admin";
import Flag from "../components/Flag";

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
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const id = useId();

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
    <main className="admin-login">
      <div className="admin-login-card">
        <p className="admin-login-brand">
          <Flag country="uy" className="admin-login-logo" />
          Uruguay Guide
        </p>
        <h1>Admin Portal</h1>
        <p className="admin-login-subtitle">Sign in to access your dashboard.</p>

        <form className="admin-login-form" onSubmit={(e) => void submit(e)}>
          <div className="admin-field">
            <label htmlFor={`${id}-email`}>Email</label>
            <input
              id={`${id}-email`}
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
              autoComplete="username"
              required
            />
          </div>
          <div className="admin-field">
            <label htmlFor={`${id}-password`}>Password</label>
            <div className="admin-password">
              <input
                id={`${id}-password`}
                type={showPassword ? "text" : "password"}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Enter your password"
                autoComplete="current-password"
                required
              />
              <button
                type="button"
                className="admin-password-toggle"
                onClick={() => setShowPassword((shown) => !shown)}
                aria-label={showPassword ? "Hide password" : "Show password"}
                aria-pressed={showPassword}
              >
                <EyeIcon crossed={showPassword} />
              </button>
            </div>
          </div>

          {error && (
            <p className="admin-login-error" role="alert">
              {error}
            </p>
          )}

          {/* Enabled while empty: the inputs are required, so the browser says what is missing. */}
          <button className="admin-login-submit" type="submit" disabled={busy}>
            {busy ? "Signing in…" : "Sign in"}
          </button>
        </form>
      </div>
    </main>
  );
}

// Crossed while the password is visible: the button then hides it.
function EyeIcon({ crossed }: { crossed: boolean }) {
  return (
    <svg
      viewBox="0 0 24 24"
      width="18"
      height="18"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.75"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12Z" />
      <circle cx="12" cy="12" r="3" />
      {crossed && <path d="M3 3l18 18" />}
    </svg>
  );
}
