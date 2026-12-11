export interface DailyUsage {
  date: string;
  input_tokens: number;
  output_tokens: number;
  requests: number;
  cost_usd: number;
}

export interface CostsReport {
  configured: boolean;
  provider: string;
  model: string;
  period_days: number;
  budget_usd: number | null;
  month_to_date_usd: number | null;
  remaining_usd: number | null;
  totals: {
    input_tokens: number;
    output_tokens: number;
    cached_input_tokens: number;
    requests: number;
    cost_usd: number;
    cost_per_1k_tokens_usd: number | null;
  } | null;
  days: DailyUsage[];
}

export class AdminError extends Error {
  constructor(public status: number) {
    super(`HTTP ${status}`);
  }
}

export const PERIODS = [7, 30, 90] as const;
export type Period = (typeof PERIODS)[number];

export async function fetchCosts(token: string, days: Period): Promise<CostsReport> {
  // Locally (APP_ENV=development, no ADMIN_TOKEN) the API answers without a token.
  const headers: HeadersInit = token ? { Authorization: `Bearer ${token}` } : {};
  const res = await fetch(`/api/admin/costs?days=${days}`, { headers });
  if (!res.ok) throw new AdminError(res.status);
  return (await res.json()) as CostsReport;
}
