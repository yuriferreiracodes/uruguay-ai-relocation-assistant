import { type FormEvent, useCallback, useEffect, useState } from "react";
import { AdminError, type CostsReport, fetchCosts } from "../api/admin";
import ColumnChart from "../components/ColumnChart";

const TOKEN_KEY = "uruguay-guide-admin-token";
// Validated pair (colorblind-safe, >= 3:1 on white): input = blue, output = orange.
const INPUT = { key: "input", label: "Input", color: "#2f5fd0" };
const OUTPUT = { key: "output", label: "Output", color: "#d0721f" };
const COST = { key: "cost", label: "Cost", color: "#2f5fd0" };

// The token only lives in this tab (sessionStorage) and goes to our own API.
function readToken(): string {
  try {
    return sessionStorage.getItem(TOKEN_KEY) ?? "";
  } catch {
    return "";
  }
}
function writeToken(token: string | null): void {
  try {
    if (token) sessionStorage.setItem(TOKEN_KEY, token);
    else sessionStorage.removeItem(TOKEN_KEY);
  } catch {
    // storage unavailable: the token stays in memory for this visit
  }
}

const compact = new Intl.NumberFormat("en-US", { notation: "compact", maximumFractionDigits: 1 });
const full = new Intl.NumberFormat("en-US");
function usd(n: number): string {
  if (n === 0) return "$0";
  const digits = Math.abs(n) >= 1 ? 2 : Math.abs(n) >= 0.01 ? 3 : 4;
  return `$${n.toFixed(digits)}`;
}
const shortDate = (iso: string) => `${iso.slice(5, 7)}/${iso.slice(8, 10)}`; // MM/DD (US)

export default function CostsPage() {
  const [token, setToken] = useState(readToken);
  const [draft, setDraft] = useState("");
  const [report, setReport] = useState<CostsReport | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  // Only shown when the API asks for a token (production, or ADMIN_TOKEN set).
  const [needsLogin, setNeedsLogin] = useState(false);

  const load = useCallback(async (t: string) => {
    setLoading(true);
    setError(null);
    try {
      setReport(await fetchCosts(t));
      setNeedsLogin(false);
    } catch (e) {
      if (e instanceof AdminError && (e.status === 401 || e.status === 404)) {
        writeToken(null);
        setToken("");
        setReport(null);
        setNeedsLogin(true);
        setError(
          e.status === 404
            ? "The admin panel is disabled (ADMIN_TOKEN not set)."
            : t
              ? "Invalid admin token."
              : null,
        );
      } else {
        setError("Could not load usage. Try again in a moment.");
      }
    } finally {
      setLoading(false);
    }
  }, []);

  // Try straight away: locally there is no token to ask for.
  useEffect(() => {
    void load(token);
  }, [token, load]);

  function signIn(e: FormEvent) {
    e.preventDefault();
    const t = draft.trim();
    if (!t) return;
    writeToken(t);
    setDraft("");
    setToken(t);
  }

  function signOut() {
    writeToken(null);
    setToken("");
    setReport(null);
  }

  if (needsLogin) {
    return (
      <main className="card costs-page costs-login">
        <p className="eyebrow">Admin</p>
        <h1>Costs control</h1>
        <p className="muted">Enter the admin token to see token usage and spend.</p>
        <form className="composer token-form" onSubmit={signIn}>
          <input
            type="password"
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            placeholder="Admin token"
            aria-label="Admin token"
            autoComplete="current-password"
          />
          <button className="btn small" type="submit" disabled={!draft.trim()}>
            Open
          </button>
        </form>
        {error && <p className="error" role="alert">{error}</p>}
      </main>
    );
  }

  const t = report?.totals;
  const days = report?.days ?? [];
  const budgetUsed =
    report?.budget_usd && report.month_to_date_usd !== null
      ? Math.min(1, report.month_to_date_usd / report.budget_usd)
      : null;

  return (
    <main className="card costs-page">
      <header className="chat-header">
        <div>
          <p className="eyebrow">Admin</p>
          <h1>Costs control</h1>
          {report && (
            <p className="muted">
              {report.provider} · <code>{report.model}</code> · last {report.period_days} days (UTC)
            </p>
          )}
        </div>
        <div className="header-actions">
          <button className="btn small" onClick={() => void load(token)} disabled={loading}>
            {loading ? "Loading…" : "Refresh"}
          </button>
          {token && (
            <button className="btn small" onClick={signOut}>
              Sign out
            </button>
          )}
        </div>
      </header>

      {error && <p className="error" role="alert">{error}</p>}
      {!report && loading && <p className="muted">Loading usage…</p>}

      {report && !report.configured && (
        <section className="setup">
          <h2>Connect the provider</h2>
          <p className="muted">
            Usage and spend come from the OpenAI organization Usage and Costs APIs, which need an
            admin key (different from the key that calls the model). Set these on the backend:
          </p>
          <pre>
            OPENAI_ADMIN_KEY=sk-admin-…{"\n"}OPENAI_PROJECT_ID=proj_…   # optional: only this app's project{"\n"}MONTHLY_BUDGET_USD=10      # optional: shows what is left
          </pre>
        </section>
      )}

      {report && t && (
        <>
          <section className="kpis">
            <div className="kpi">
              <span className="kpi-label">Spend · {report.period_days} days</span>
              <span className="kpi-value">{usd(t.cost_usd)}</span>
              <span className="kpi-sub">{full.format(t.requests)} requests</span>
            </div>
            <div className="kpi">
              <span className="kpi-label">This month</span>
              <span className="kpi-value">{usd(report.month_to_date_usd ?? 0)}</span>
              {report.budget_usd !== null ? (
                <>
                  <span className="kpi-sub">
                    {usd(Math.max(0, report.remaining_usd ?? 0))} left of {usd(report.budget_usd)}
                  </span>
                  <span
                    className={`meter${budgetUsed !== null && budgetUsed >= 0.8 ? " warn" : ""}`}
                    role="meter"
                    aria-valuemin={0}
                    aria-valuemax={100}
                    aria-valuenow={Math.round((budgetUsed ?? 0) * 100)}
                    aria-label="Monthly budget used"
                  >
                    <span style={{ width: `${(budgetUsed ?? 0) * 100}%` }} />
                  </span>
                </>
              ) : (
                <span className="kpi-sub">No budget set (MONTHLY_BUDGET_USD)</span>
              )}
            </div>
            <div className="kpi">
              <span className="kpi-label">Tokens</span>
              <span className="kpi-value">{compact.format(t.input_tokens + t.output_tokens)}</span>
              <span className="kpi-sub">
                {compact.format(t.input_tokens)} in · {compact.format(t.output_tokens)} out
              </span>
            </div>
            <div className="kpi">
              <span className="kpi-label">Cost per 1K tokens</span>
              <span className="kpi-value">
                {t.cost_per_1k_tokens_usd !== null ? usd(t.cost_per_1k_tokens_usd) : "—"}
              </span>
              <span className="kpi-sub">input + output, blended</span>
            </div>
          </section>

          <ColumnChart
            title="Tokens per day"
            labels={days.map((d) => shortDate(d.date))}
            series={[INPUT, OUTPUT]}
            values={[days.map((d) => d.input_tokens), days.map((d) => d.output_tokens)]}
            format={(n) => compact.format(n)}
            ariaLabel="Input and output tokens per day, last 30 days"
          />
          <ColumnChart
            title="Cost per day (USD)"
            labels={days.map((d) => shortDate(d.date))}
            series={[COST]}
            values={[days.map((d) => d.cost_usd)]}
            format={usd}
            ariaLabel="Cost in US dollars per day, last 30 days"
          />

          <details className="table-view">
            <summary>Daily table</summary>
            <table>
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Requests</th>
                  <th>Input</th>
                  <th>Output</th>
                  <th>Cost</th>
                </tr>
              </thead>
              <tbody>
                {[...days].reverse().map((d) => (
                  <tr key={d.date}>
                    <td>{shortDate(d.date)}</td>
                    <td>{full.format(d.requests)}</td>
                    <td>{full.format(d.input_tokens)}</td>
                    <td>{full.format(d.output_tokens)}</td>
                    <td>{usd(d.cost_usd)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </details>
          <p className="disclaimer-note muted">
            Provider data can lag a few minutes. Costs are what OpenAI bills; the budget is a local
            reference, it does not block requests.
          </p>
        </>
      )}
    </main>
  );
}
