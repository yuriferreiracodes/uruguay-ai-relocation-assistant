import { type FormEvent, useEffect, useId, useState } from "react";
import { AdminError, fetchSession, login } from "../api/admin";
import Flag from "../components/Flag";
import { EyeIcon } from "../components/Icons";

const COSTS_PANEL_URL = "/costs-control";

function signInErrorMessage(error: unknown): string {
  if (!(error instanceof AdminError)) return "Could not sign in. Check your connection.";
  if (error.status === 401) return "Invalid email or password.";
  if (error.status === 404) return "Admin sign-in is not available (no database configured).";
  if (error.status === 429) return "Too many attempts. Wait a minute and try again.";
  return "Could not sign in. Try again in a moment.";
}

export default function AdminLoginPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const id = useId();

  // Already signed in: skip the form.
  useEffect(() => {
    fetchSession().then(
      () => window.location.replace(COSTS_PANEL_URL),
      () => undefined,
    );
  }, []);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setSubmitting(true);
    setErrorMessage(null);
    try {
      await login(email.trim(), password);
      window.location.assign(COSTS_PANEL_URL);
    } catch (error) {
      setErrorMessage(signInErrorMessage(error));
      setPassword("");
      setSubmitting(false);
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

        <form className="admin-login-form" onSubmit={(e) => void handleSubmit(e)}>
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

          {errorMessage && (
            <p className="admin-login-error" role="alert">
              {errorMessage}
            </p>
          )}

          {/* Enabled while empty: the inputs are required, so the browser says what is missing. */}
          <button className="admin-login-submit" type="submit" disabled={submitting}>
            {submitting ? "Signing in…" : "Sign in"}
          </button>
        </form>
      </div>
    </main>
  );
}
