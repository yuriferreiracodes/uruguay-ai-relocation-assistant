import { useCallback, useEffect, useState } from "react";
import { AdminError, type CostsReport, fetchCosts, logout, type Period, PERIODS } from "../api/admin";
import BrandMark from "../components/BrandMark";
import ColumnChart from "../components/ColumnChart";
import { RefreshIcon, SignOutIcon } from "../components/Icons";
import UsageKpis from "../components/UsageKpis";
import { formatCompact, formatDay, formatTime, formatUsd } from "../format";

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

  const loadReport = useCallback(async (refresh = false) => {
    setLoading(true);
    setErrorMessage(null);
    try {
      setReport(await fetchCosts(period, refresh));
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
    <main className="costs-page">
      <header className="costs-header">
        <BrandMark />
        <div>
          <h1>Usage &amp; Costs</h1>
          {report && (
            <p className="muted">
              {report.provider} · <code>{report.model}</code> · UTC
              {report.updated_at && <> · updated {formatTime(report.updated_at)}</>}
            </p>
          )}
        </div>
        <div className="costs-actions">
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
          <button className="btn" onClick={() => void loadReport(true)} disabled={loading}>
            <RefreshIcon />
            {loading ? "Loading…" : "Refresh"}
          </button>
          <button className="btn" onClick={() => void signOut()}>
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
      {report?.stale && (
        <p className="error" role="status">
          OpenAI is not answering right now. These are the last known numbers.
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
          <p className="muted">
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

// The brand's blues, dark and light (both >= 3:1 on white). They differ in lightness, so color
// blind people can tell them apart too.
const INPUT_COLOR = "#1d4e89";
const OUTPUT_COLOR = "#4a93d4";
const COST_COLOR = INPUT_COLOR;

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
