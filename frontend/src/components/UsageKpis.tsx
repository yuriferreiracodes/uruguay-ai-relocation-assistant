import type { ReactNode } from "react";
import type { CostsReport, UsageTotals } from "../api/admin";
import { formatCompact, formatNumber, formatUsd } from "../format";

const BUDGET_WARNING_SHARE = 0.8;

interface Props {
  report: CostsReport;
  totals: UsageTotals;
}

// The row of headline numbers at the top of the costs panel.
export default function UsageKpis({ report, totals }: Props) {
  const monthToDate = report.month_to_date_usd ?? 0;
  const costPer1kTokens = totals.cost_per_1k_tokens_usd;

  return (
    <section className="kpis">
      <Kpi label={`Spend · ${report.period_days} days`} value={formatUsd(totals.cost_usd)}>
        <span className="kpi-sub">{formatNumber(totals.requests)} requests</span>
      </Kpi>
      <Kpi label="This month" value={formatUsd(monthToDate)}>
        {report.budget_usd !== null ? (
          <BudgetStatus
            budget={report.budget_usd}
            spent={monthToDate}
            remaining={report.remaining_usd ?? 0}
          />
        ) : (
          <span className="kpi-sub">No budget set (MONTHLY_BUDGET_USD)</span>
        )}
      </Kpi>
      <Kpi label="Tokens" value={formatCompact(totals.input_tokens + totals.output_tokens)}>
        <span className="kpi-sub">
          {formatCompact(totals.input_tokens)} in · {formatCompact(totals.output_tokens)} out
        </span>
      </Kpi>
      <Kpi label="Cost per 1K tokens" value={costPer1kTokens !== null ? formatUsd(costPer1kTokens) : "—"}>
        <span className="kpi-sub">input + output, blended</span>
      </Kpi>
    </section>
  );
}

function Kpi({ label, value, children }: { label: string; value: string; children: ReactNode }) {
  return (
    <div className="kpi">
      <span className="kpi-label">{label}</span>
      <span className="kpi-value">{value}</span>
      {children}
    </div>
  );
}

// What is left of the monthly budget, and a bar with the share already used.
function BudgetStatus({ budget, spent, remaining }: { budget: number; spent: number; remaining: number }) {
  const usedShare = budget === 0 ? 0 : Math.min(1, spent / budget);
  const usedPercent = usedShare * 100;

  return (
    <>
      <span className="kpi-sub">
        {formatUsd(Math.max(0, remaining))} left of {formatUsd(budget)}
      </span>
      <span
        className={usedShare >= BUDGET_WARNING_SHARE ? "meter warn" : "meter"}
        role="meter"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(usedPercent)}
        aria-label="Monthly budget used"
      >
        <span style={{ width: `${usedPercent}%` }} />
      </span>
    </>
  );
}
