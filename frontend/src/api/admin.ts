export interface DailyUsage {
  date: string;
  input_tokens: number;
  output_tokens: number;
  requests: number;
  cost_usd: number;
}

export interface UsageTotals {
  input_tokens: number;
  output_tokens: number;
  cached_input_tokens: number;
  requests: number;
  cost_usd: number;
  cost_per_1k_tokens_usd: number | null;
}

export interface CostsReport {
  configured: boolean;
  provider: string;
  model: string;
  period_days: number;
  budget_usd: number | null;
  month_to_date_usd: number | null;
  remaining_usd: number | null;
  totals: UsageTotals | null;
  days: DailyUsage[];
  updated_at: string | null; // when the backend read the provider
  stale: boolean; // the provider could not be read now: these are the last known numbers
}

export class AdminError extends Error {
  constructor(public status: number) {
    super(`HTTP ${status}`);
  }
}

export const PERIODS = [7, 30, 90] as const;
export type Period = (typeof PERIODS)[number];

export interface AdminSession {
  email: string;
}

// The session is an HttpOnly cookie set by the API: the browser sends it, JavaScript never sees it.
async function requestAdmin<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api/admin/${path}`, init);
  if (!response.ok) throw new AdminError(response.status);
  if (response.status === 204) return undefined as T; // no body to parse
  return (await response.json()) as T;
}

// The backend keeps the numbers for a few minutes; `refresh` makes it read the provider again.
export const fetchCosts = (days: Period, refresh = false) =>
  requestAdmin<CostsReport>(`costs?days=${days}${refresh ? "&refresh=true" : ""}`);
export const fetchSession = () => requestAdmin<AdminSession>("me");
export const logout = () => requestAdmin<void>("logout", { method: "POST" });
export const login = (email: string, password: string) =>
  requestAdmin<AdminSession>("login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
