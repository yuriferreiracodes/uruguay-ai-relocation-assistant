// Number and date formats of the costs panel, which is in English only.

const compactNumber = new Intl.NumberFormat("en-US", { notation: "compact", maximumFractionDigits: 1 });
const fullNumber = new Intl.NumberFormat("en-US");
const monthAndDay = new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", timeZone: "UTC" });
const hourAndMinute = new Intl.DateTimeFormat("en-US", { hour: "2-digit", minute: "2-digit", hourCycle: "h23", timeZone: "UTC" });

// 40800 -> "40.8K"
export const formatCompact = (value: number) => compactNumber.format(value);

// 12345 -> "12,345"
export const formatNumber = (value: number) => fullNumber.format(value);

// Small amounts get more decimals: 4.57 -> "$4.57", 0.0123 -> "$0.012", 0.005 -> "$0.0050"
export function formatUsd(amount: number): string {
  if (amount === 0) return "$0";
  const size = Math.abs(amount);
  if (size >= 1) return `$${amount.toFixed(2)}`;
  if (size >= 0.01) return `$${amount.toFixed(3)}`;
  return `$${amount.toFixed(4)}`;
}

// "2026-12-11" -> "Dec 11". The dates are UTC days, so they are also formatted in UTC.
export const formatDay = (isoDate: string) => monthAndDay.format(new Date(`${isoDate}T00:00:00Z`));

// "2026-12-11T14:32:10Z" -> "14:32", in UTC like the rest of the panel.
export const formatTime = (isoDateTime: string) => hourAndMinute.format(new Date(isoDateTime));
