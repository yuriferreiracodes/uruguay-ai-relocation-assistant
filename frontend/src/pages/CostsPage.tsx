import { type FormEvent, type ReactNode, useCallback, useEffect, useState } from "react";
import { AdminError, type CostsReport, fetchCosts, type Period, PERIODS } from "../api/admin";
import ColumnChart from "../components/ColumnChart";

const TOKEN_KEY = "uruguay-guide-admin-token";
// Validated pair (CVD-safe, >= 3:1 on white): input = blue, output = lighter steel blue.
const INPUT = { key: "input", label: "Input", color: "#2f5fd0" };
const OUTPUT = { key: "output", label: "Output", color: "#7290d4" };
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
// "2026-12-11" -> "Dec 11". The dates are UTC days, so format them in UTC.
const dayFormat = new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", timeZone: "UTC" });
const shortDate = (iso: string) => dayFormat.format(new Date(`${iso}T00:00:00Z`));

function Kpi({ label, value, children }: { label: string; value: string; children: ReactNode }) {
  return (
    <div className="kpi">
      <span className="kpi-label">{label}</span>
      <span className="kpi-value">{value}</span>
      {children}
    </div>
  );
}

export default function CostsPage() {
  const [token, setToken] = useState(readToken);
  const [draft, setDraft] = useState("");
  const [days, setDays] = useState<Period>(30);
  const [hideEmpty, setHideEmpty] = useState(true);
  const [report, setReport] = useState<CostsReport | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  // Only shown when the API asks for a token (production, or ADMIN_TOKEN set).
  const [needsLogin, setNeedsLogin] = useState(false);

  const load = useCallback(async (auth: string, period: Period) => {
    setLoading(true);
    setError(null);
    try {
      setReport(await fetchCosts(auth, period));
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
            : auth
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
    void load(token, days);
  }, [token, days, load]);

  function signIn(e: FormEvent) {
    e.preventDefault();
    const value = draft.trim();
    if (!value) return;
    writeToken(value);
    setDraft("");
    setToken(value);
  }

  function signOut() {
    writeToken(null);
    setToken("");
    setReport(null);
  }

  if (needsLogin) {
    return (
      <main className="card costs-page costs-login">
        <h1>Usage &amp; Costs</h1>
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

  const totals = report?.totals;
  const daily = report?.days ?? [];
  const labels = daily.map((d) => shortDate(d.date));
  const rows = [...daily].reverse().filter((d) => !hideEmpty || d.requests > 0 || d.cost_usd > 0);
  const budgetUsed =
    report?.budget_usd && report.month_to_date_usd !== null
      ? Math.min(1, report.month_to_date_usd / report.budget_usd)
      : null;

  return (
    <main className="card costs-page">
      <header className="chat-header">
        <div>
          <h1>Usage &amp; Costs</h1>
          {report && (
            <p className="muted">
              {report.provider} · <code>{report.model}</code> · UTC
            </p>
          )}
        </div>
        <div className="header-actions">
          <div className="segmented" role="group" aria-label="Period">
            {PERIODS.map((p) => (
              <button key={p} aria-pressed={p === days} onClick={() => setDays(p)} disabled={loading}>
                {p} days
              </button>
            ))}
          </div>
          <button className="btn small" onClick={() => void load(token, days)} disabled={loading}>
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

      {report && totals && (
        <>
          <section className="kpis">
            <Kpi label={`Spend · ${report.period_days} days`} value={usd(totals.cost_usd)}>
              <span className="kpi-sub">{full.format(totals.requests)} requests</span>
            </Kpi>
            <Kpi label="This month" value={usd(report.month_to_date_usd ?? 0)}>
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
            </Kpi>
            <Kpi label="Tokens" value={compact.format(totals.input_tokens + totals.output_tokens)}>
              <span className="kpi-sub">
                {compact.format(totals.input_tokens)} in · {compact.format(totals.output_tokens)} out
              </span>
            </Kpi>
            <Kpi
              label="Cost per 1K tokens"
              value={totals.cost_per_1k_tokens_usd !== null ? usd(totals.cost_per_1k_tokens_usd) : "—"}
            >
              <span className="kpi-sub">input + output, blended</span>
            </Kpi>
          </section>

          <div className="charts">
            <ColumnChart
              title="Tokens per day"
              labels={labels}
              series={[INPUT, OUTPUT]}
              values={[daily.map((d) => d.input_tokens), daily.map((d) => d.output_tokens)]}
              format={(n) => compact.format(n)}
              ariaLabel={`Input and output tokens per day, last ${report.period_days} days`}
            />
            <ColumnChart
              title="Cost per day (USD)"
              labels={labels}
              series={[COST]}
              values={[daily.map((d) => d.cost_usd)]}
              format={usd}
              ariaLabel={`Cost in US dollars per day, last ${report.period_days} days`}
            />
          </div>

          <details className="table-view">
            <summary>Daily table</summary>
            <label className="table-filter">
              <input type="checkbox" checked={hideEmpty} onChange={(e) => setHideEmpty(e.target.checked)} />
              Hide days without usage
            </label>
            {rows.length > 0 ? (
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
                  {rows.map((d) => (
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
            ) : (
              <p className="muted">No usage in this period.</p>
            )}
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
