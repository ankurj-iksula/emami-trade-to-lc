// Purpose: number and money formatting used on every screen (one format, en-US grouping).
export const fmt = (n: number) => n.toLocaleString('en-US');
export const usd = (n: number) => 'USD ' + Math.round(n).toLocaleString('en-US');
export const usdM = (n: number) => 'USD ' + (n / 1e6).toFixed(2) + 'M';
export const pct = (n: number, d = 0) => n.toFixed(d) + '%';
export const plural = (n: number, one: string, many = one + 's') => `${n} ${n === 1 ? one : many}`;

/** Shown for a value the system does not hold (the live API returns null for it). */
export const NR = 'Not recorded';
/** A value as text, or "Not recorded" when it is null, undefined or empty. */
export const show = <T,>(v: T | null | undefined, f: (x: T) => string = String) => (v == null || v === '' ? NR : f(v));
/** A bank's limit and usage in USD million, or null when either is not recorded. */
export const bankLimit = (b: { limitM: number | null; usedM: number | null }) =>
  b.limitM != null && b.usedM != null && b.limitM > 0 ? { limit: b.limitM, used: b.usedM, left: b.limitM - b.usedM, ratio: b.usedM / b.limitM } : null;

/** A server ISO time shown as "17 Dec 2026, 10:42"; a text time from demo data is shown as it is. */
export const when = (s: string | null | undefined) => {
  if (!s) return NR;
  if (!/^\d{4}-\d{2}-\d{2}/.test(s)) return s;
  const d = new Date(s);
  if (Number.isNaN(d.getTime())) return s;
  const day = d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });
  return /T\d/.test(s) ? `${day}, ${d.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' })}` : day;
};
