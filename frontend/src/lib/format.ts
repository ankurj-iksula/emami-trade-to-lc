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
/** Shown for a trade value not read from a document yet. */
export const NF = 'Not found yet';
/** A quantity with its tolerance, for example "6,000 MT, +/- 2%"; "Not found yet" when it was not read. */
export const mt = (qty: number | null | undefined, tol?: number | null) => (qty ? `${fmt(qty)} MT${tol != null ? `, +/- ${tol}%` : ''}` : NF);
/** A bank's limit and usage in USD million, or null when either is not recorded. */
export const bankLimit = (b: { limitM: number | null; usedM: number | null }) =>
  b.limitM != null && b.usedM != null && b.limitM > 0 ? { limit: b.limitM, used: b.usedM, left: b.limitM - b.usedM, ratio: b.usedM / b.limitM } : null;

const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
/** The parts of a time in India, where the users work, whatever time zone the browser is in. */
const IST = new Intl.DateTimeFormat('en-GB', { timeZone: 'Asia/Kolkata', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' });

/** A server date as "09 Sep 2025" and a server time as "09 Sep 2025, 10:42" (India time); a text
 *  time is shown as it is. */
export const when = (s: string | null | undefined) => {
  if (!s) return NR;
  const m = /^(\d{4})-(\d{2})-(\d{2})(T\d)?/.exec(s);
  // A time already in words keeps its day and gets the same comma.
  if (!m) return s.replace(/^(\d{2} [A-Z][a-z]{2} \d{4}) (\d{2}:\d{2})$/, '$1, $2');
  if (!m[4]) return `${m[3]} ${MON[Number(m[2]) - 1]} ${m[1]}`;
  const d = new Date(s);
  if (Number.isNaN(d.getTime())) return s;
  const x = Object.fromEntries(IST.formatToParts(d).map((q) => [q.type, q.value]));
  return `${x.day} ${MON[Number(x.month) - 1]} ${x.year}, ${x.hour}:${x.minute}`;
};
