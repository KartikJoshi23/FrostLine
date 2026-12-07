// Numbers and times as the dashboard shows them: British English, UTC, tabular figures. Each kind
// of number is written one way everywhere (PK5): counts with thousands separators, scores with two
// decimals, intervals as "95% interval 2 to 8", dates as "7 Dec 2026", times as "19:40 UTC".

const whole = new Intl.NumberFormat("en-GB", { maximumFractionDigits: 0 });
const one = new Intl.NumberFormat("en-GB", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const two = new Intl.NumberFormat("en-GB", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const small = new Intl.NumberFormat("en-GB", { maximumSignificantDigits: 2 });
const day = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: "UTC",
});

export const fmtInt = (n: number): string => whole.format(n);
export const fmt1 = (n: number): string => one.format(n);
export const fmt2 = (n: number): string => two.format(n);
export const fmtPct = (share: number, digits = 0): string => `${(share * 100).toFixed(digits)}%`;

/** A score from 0 to 1: two decimals, or two significant figures below 0.01, so that a small
 * score is not written as "0.00" (scene 7's meter: 0.0013). */
export function fmtScore(n: number): string {
  return n === 0 || Math.abs(n) >= 0.01 ? two.format(n) : small.format(n);
}

/** A 95% interval, written the same way in every scene. */
export function fmtInterval(lo: number, hi: number, write: (n: number) => string): string {
  return `95% interval ${write(lo)} to ${write(hi)}`;
}

export function utcTime(ms: number): string {
  return `${new Date(ms).toISOString().slice(11, 19)} UTC`;
}

/** Hours and minutes, UTC: "19:40 UTC". */
export function utcClock(ms: number): string {
  return `${new Date(ms).toISOString().slice(11, 16)} UTC`;
}

export function utcDate(ms: number): string {
  return day.format(new Date(ms));
}

/** "7 Dec 2026, 19:40 UTC". */
export function utcDateTime(ms: number): string {
  return `${utcDate(ms)}, ${utcClock(ms)}`;
}

// The API sends dates as "2026-12-07" and times as ISO 8601 in UTC; a text that is not a date is
// shown as it comes.

/** "2026-12-07" as "7 Dec 2026". */
export function fmtDay(iso: string): string {
  const ms = Date.parse(iso);
  return Number.isNaN(ms) ? iso : utcDate(ms);
}

/** A span of days: "1 Nov to 4 Dec 2026", with the year once when both days share it. */
export function fmtDays(first: string, last: string): string {
  const [a, b] = [fmtDay(first), fmtDay(last)];
  const year = /\s\d{4}$/;
  return year.test(a) && a.slice(-4) === b.slice(-4) ? `${a.slice(0, -5)} to ${b}` : `${a} to ${b}`;
}

/** "2026-12-07T19:40:00Z" as "7 Dec 2026, 19:40 UTC". */
export function fmtWhen(iso: string): string {
  const ms = Date.parse(iso);
  return Number.isNaN(ms) ? iso : utcDateTime(ms);
}

/** A time beside the date it belongs to: "19:40 UTC" on that date, with the date on another. */
export function fmtTimeOn(day: string, iso: string): string {
  const ms = Date.parse(iso);
  if (Number.isNaN(ms)) return iso;
  return new Date(ms).toISOString().slice(0, 10) === day ? utcClock(ms) : utcDateTime(ms);
}

/** A SHA-256 or a Merkle root shortened for display: its first 12 hex digits. */
export function shortSha(sha: string): string {
  return sha.length > 12 ? `${sha.slice(0, 12)}…` : sha;
}

/** A transaction hash shortened for display; hashes are not addresses. */
export function shortHash(hash: string): string {
  return hash.length > 14 ? `${hash.slice(0, 8)}…${hash.slice(-6)}` : hash;
}
