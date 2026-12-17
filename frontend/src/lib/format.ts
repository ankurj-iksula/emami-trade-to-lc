// Purpose: number and money formatting used on every screen (one format, en-US grouping).
export const fmt = (n: number) => n.toLocaleString('en-US');
export const usd = (n: number) => 'USD ' + Math.round(n).toLocaleString('en-US');
export const usdM = (n: number) => 'USD ' + (n / 1e6).toFixed(2) + 'M';
export const pct = (n: number, d = 0) => n.toFixed(d) + '%';
export const plural = (n: number, one: string, many = one + 's') => `${n} ${n === 1 ? one : many}`;
