// Numbers and times as the dashboard shows them: British English, UTC, tabular figures.

const whole = new Intl.NumberFormat("en-GB", { maximumFractionDigits: 0 });
const two = new Intl.NumberFormat("en-GB", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const day = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: "UTC",
});

export const fmtInt = (n: number): string => whole.format(n);
export const fmt2 = (n: number): string => two.format(n);
export const fmtPct = (share: number, digits = 0): string => `${(share * 100).toFixed(digits)}%`;

export function utcTime(ms: number): string {
  return `${new Date(ms).toISOString().slice(11, 19)} UTC`;
}

export function utcDate(ms: number): string {
  return day.format(new Date(ms));
}

/** A transaction hash shortened for display; hashes are not addresses. */
export function shortHash(hash: string): string {
  return hash.length > 14 ? `${hash.slice(0, 8)}…${hash.slice(-6)}` : hash;
}
