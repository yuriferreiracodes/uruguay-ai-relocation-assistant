import { useCallback, useEffect, useState } from "react";
import { AdminError, type CostsReport, fetchCosts, logout, type Period, PERIODS } from "../api/admin";
import ColumnChart from "../components/ColumnChart";
import { RefreshIcon, SignOutIcon } from "../components/Icons";
import UsageKpis from "../components/UsageKpis";
import { formatCompact, formatDay, formatUsd } from "../format";

const LOGIN_URL = "/admin";
const DEFAULT_PERIOD: Period = 30;

// The period lives in the URL (?days=7), so a reload or a shared link keeps it.
function readPeriodFromUrl(): Period {
  const days = Number(new URLSearchParams(window.location.search).get("days"));
  return PERIODS.find((period) => period === days) ?? DEFAULT_PERIOD;
}

function isAdminError(error: unknown, status: number): boolean {
  return error instanceof AdminError && error.status === status;
}

export default function CostsPage() {
  const [period, setPeriod] = useState<Period>(readPeriodFromUrl);
  const [report, setReport] = useState<CostsReport | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const loadReport = useCallback(async () => {
    setLoading(true);
    setErrorMessage(null);
    try {
      setReport(await fetchCosts(period));
    } catch (error) {
      if (isAdminError(error, 401)) {
        // Not signed in, or the session expired.
        window.location.replace(LOGIN_URL);
      } else if (isAdminError(error, 404)) {
        setErrorMessage("The admin panel is not available (no database configured).");
      } else {
        setErrorMessage("Could not load usage. Try again in a moment.");
      }
    } finally {
      setLoading(false);
    }
  }, [period]);

  useEffect(() => {
    void loadReport();
  }, [loadReport]);

  // replaceState: switching the period does not add browser history entries.
  useEffect(() => {
    const url = new URL(window.location.href);
    url.searchParams.set("days", String(period));
    window.history.replaceState(null, "", url);
  }, [period]);

  async function signOut() {
    try {
      await logout();
    } finally {
      window.location.assign(LOGIN_URL);
    }
  }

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
            {PERIODS.map((days) => (
              <button
                key={days}
                aria-pressed={days === period}
                onClick={() => setPeriod(days)}
                disabled={loading}
              >
                {days} days
              </button>
            ))}
          </div>
          <button className="btn small with-icon" onClick={() => void loadReport()} disabled={loading}>
            <RefreshIcon />
            {loading ? "Loading…" : "Refresh"}
          </button>
          <button className="btn small with-icon" onClick={() => void signOut()}>
            <SignOutIcon />
            Sign out
          </button>
        </div>
      </header>

      {errorMessage && (
        <p className="error" role="alert">
          {errorMessage}
        </p>
      )}
      {!report && loading && <p className="muted">Loading usage…</p>}
      {report && !report.configured && <ProviderSetup />}
      {report?.totals && (
        <>
          <UsageKpis report={report} totals={report.totals} />
          <DailyCharts report={report} />
          <a className="table-link" href="/costs-control/daily">
            Daily table →
          </a>
          <p className="disclaimer-note muted">
            Provider data can lag a few minutes. Costs are what OpenAI bills; the budget is a local
            reference, it does not block requests.
          </p>
        </>
      )}
    </main>
  );
}

const SETUP_VARIABLES = `OPENAI_ADMIN_KEY=sk-admin-…
OPENAI_PROJECT_ID=proj_…   # optional: only this app's project
MONTHLY_BUDGET_USD=10      # optional: shows what is left`;

function ProviderSetup() {
  return (
    <section className="setup">
      <h2>Connect the provider</h2>
      <p className="muted">
        Usage and spend come from the OpenAI organization Usage and Costs APIs, which need an
        admin key (different from the key that calls the model). Set these on the backend:
      </p>
      <pre>{SETUP_VARIABLES}</pre>
    </section>
  );
}

// Validated pair (CVD-safe, >= 3:1 on white): input = blue, output = lighter steel blue.
const INPUT_COLOR = "#2f5fd0";
const OUTPUT_COLOR = "#7290d4";
const COST_COLOR = "#2f5fd0";

function DailyCharts({ report }: { report: CostsReport }) {
  const { days, period_days } = report;
  const labels = days.map((day) => formatDay(day.date));

  return (
    <div className="charts">
      <ColumnChart
        title="Tokens per day"
        labels={labels}
        series={[
          { label: "Input", color: INPUT_COLOR, values: days.map((day) => day.input_tokens) },
          { label: "Output", color: OUTPUT_COLOR, values: days.map((day) => day.output_tokens) },
        ]}
        formatValue={formatCompact}
        ariaLabel={`Input and output tokens per day, last ${period_days} days`}
      />
      <ColumnChart
        title="Cost per day (USD)"
        labels={labels}
        series={[{ label: "Cost", color: COST_COLOR, values: days.map((day) => day.cost_usd) }]}
        formatValue={formatUsd}
        ariaLabel={`Cost in US dollars per day, last ${period_days} days`}
      />
    </div>
  );
}
