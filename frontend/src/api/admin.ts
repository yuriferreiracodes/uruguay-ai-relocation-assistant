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

export interface AdminSession {
  email: string;
}

// The session is an HttpOnly cookie set by the API: the browser sends it, JavaScript never sees it.
async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`/api/admin/${path}`, init);
  if (!res.ok) throw new AdminError(res.status);
  return (res.status === 204 ? undefined : await res.json()) as T;
}

export const fetchCosts = (days: Period) => call<CostsReport>(`costs?days=${days}`);
export const fetchSession = () => call<AdminSession>("me");
export const logout = () => call<void>("logout", { method: "POST" });
export const login = (email: string, password: string) =>
  call<AdminSession>("login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
