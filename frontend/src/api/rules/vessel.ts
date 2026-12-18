// Purpose: the Step 3 vessel checklist. Only the four checks of the 9 June scope are built: IMO
// number, capacity, insurance and class (Q7). Vessel age and demurrage are admin settings whose limit
// starts empty; while a limit is empty the line says "Check by hand". The system never converts units
// or guesses a value: a value it cannot judge is "Check by hand" and a missing value is flagged.
// Scope: BRD S3-W05, S3-W06, S3-F02 to S3-F05, S3-A04; defaults Q7, Q8, Q-S3-A04-1, Q-S3-F03-1, Q-S3-F04-1.
// Pure functions; the test data uses them and the backend owns the real rule.
import type { CheckResult, Lists, Rule } from '../types';

const MONTHS = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'];

/** Reads an ISO time, "27 Feb 2026" or "13 Aug 2025 09:12" as a time value; null when it cannot be read. */
export function parseDay(s: string | null | undefined): number | null {
  if (s && /^\d{4}-\d{2}-\d{2}/.test(s)) { const iso = Date.parse(s); return Number.isNaN(iso) ? null : iso; }
  const m = /(\d{1,2})\s+([A-Za-z]{3})[a-z]*\s+(\d{4})(?:,?\s+(\d{1,2}):(\d{2}))?/.exec(s ?? '');
  if (!m) return null;
  const mon = MONTHS.indexOf(m[2].toLowerCase());
  if (mon < 0) return null;
  return Date.UTC(Number(m[3]), mon, Number(m[1]), Number(m[4] ?? 0), Number(m[5] ?? 0));
}

/** The first number in a text, ignoring thousands separators ("48,650 cubic metres" gives 48650). */
export function numberIn(s: string | null | undefined): number | null {
  const m = /-?\d[\d,]*(?:\.\d+)?/.exec(s ?? '');
  if (!m) return null;
  const n = Number(m[0].replace(/,/g, ''));
  return Number.isFinite(n) ? n : null;
}

const fmt = (n: number) => n.toLocaleString('en-US');

/** The vessel values the checklist reads, by Q88 key. An empty string means not found. */
export interface CheckInput {
  values: Partial<Record<string, string>>;
  /** Contract quantity in MT and its tolerance in percent. */
  qtyMt: number; tolPct: number;
  /** The date insurance is judged against: the vessel ETA, or today when there is no ETA (Q8). */
  judgeDate: string; judgeLabel: 'the vessel ETA' | 'today';
  /** The year used for the vessel age. */
  year: number;
}

type Line = Pick<CheckResult, 'actual' | 'result' | 'note'>;
const has = (v: string | undefined): v is string => !!v && v.trim() !== '';

function imoLine(v: CheckInput['values']): Line {
  if (!has(v.imo)) return has(v.emailImo)
    ? { actual: `Q88: not found. Nomination email: ${v.emailImo}`, result: 'flag', note: 'The check needs the IMO number from the Q88. The Q88 gives none, so the email value is not confirmed. Check it against the vessel papers.' }
    : { actual: 'Not found in the Q88', result: 'flag', note: 'The Q88 gives no IMO number. Type it from the vessel papers.' };
  if (has(v.emailImo) && v.emailImo.replace(/\D/g, '') !== v.imo.replace(/\D/g, ''))
    return { actual: `Q88: ${v.imo}. Nomination email: ${v.emailImo}`, result: 'flag', note: `The IMO number in the nomination email is not the one in the Q88. The check used the Q88 value, ${v.imo}.` };
  return { actual: v.imo, result: 'pass', note: 'The check used the Q88 value. The nomination email gives the same number or none.' };
}

function capacityLine(v: CheckInput['values'], qty: number, tol: number): Line {
  const need = Math.ceil(qty * (1 + tol / 100));
  const mt = numberIn(v.capacityMt);
  const cbm = numberIn(v.capacityCbm);
  if (mt != null) {
    const ok = mt >= need;
    return { actual: `${fmt(mt)} MT against ${fmt(need)} MT (contract quantity plus ${tol}%)`, result: ok ? 'pass' : 'flag', note: ok ? 'The capacity in MT covers the contract quantity plus tolerance.' : 'The capacity in MT is less than the contract quantity plus tolerance.' };
  }
  if (cbm != null) return { actual: `${fmt(cbm)} cubic metres. Contract: ${fmt(qty)} MT plus or minus ${tol}%`, result: 'hand', note: 'The Q88 gives cubic metres only. The system does not convert cubic metres to MT. Check by hand.' };
  return { actual: 'Not found in the Q88', result: 'flag', note: 'The Q88 gives no cargo capacity.' };
}

function insuranceLine(v: CheckInput['values'], judge: number | null, label: string, judgeText: string): Line {
  const parts: string[] = [];
  const problems: string[] = [];
  const cover = (name: string, insurer: string | undefined, expiry: string | undefined) => {
    if (!has(insurer) && !has(expiry)) { parts.push(`${name}: not found`); problems.push(`${name} cover is not found`); return; }
    const exp = parseDay(expiry);
    if (exp == null) { parts.push(`${name}: ${has(insurer) ? insurer : 'insurer not found'}, expiry not found`); problems.push(`${name} expiry is not found`); return; }
    const valid = judge == null || exp >= judge;
    parts.push(`${name}: ${has(insurer) ? insurer + ', ' : ''}expires ${expiry}, ${valid ? 'Valid' : 'Expired'}`);
    if (!valid) problems.push(`${name} cover expires before ${label} (${judgeText})`);
  };
  cover('P and I', v.piClub, v.piExpiry);
  cover('Hull and machinery', v.hmInsurer, v.hmExpiry);
  return problems.length
    ? { actual: parts.join('. '), result: 'flag', note: `${problems.join('. ')}.` }
    : { actual: parts.join('. '), result: 'pass', note: `Both covers are valid on ${label} (${judgeText}).` };
}

function classLine(v: CheckInput['values'], lists: Lists): Line {
  if (!has(v.classSociety)) return { actual: 'Not found in the Q88', result: 'flag', note: 'The Q88 gives no class society.' };
  if (!lists.classSocieties.length) return { actual: v.classSociety, result: 'hand', note: 'The admin has not set a list of approved class societies. Check by hand.' };
  const ok = lists.classSocieties.some((c) => c.trim().toLowerCase() === v.classSociety!.trim().toLowerCase());
  return { actual: v.classSociety, result: ok ? 'pass' : 'flag', note: ok ? 'The class society is on the approved list.' : 'The class society is not on the approved list.' };
}

function ageLine(v: CheckInput['values'], rule: Rule, year: number): Line {
  const built = numberIn(v.built);
  const age = built != null ? year - built : null;
  const actual = age != null ? `${age} years (built ${built})` : 'Year built not found';
  if (rule.limit == null) return { actual, result: 'hand', note: 'No age limit is set by the admin. Check by hand.' };
  if (age == null) return { actual, result: 'hand', note: 'The year built is not found. Check by hand.' };
  const ok = age < rule.limit;
  return { actual, result: ok ? 'pass' : 'flag', note: ok ? `Under the ${rule.limit} year limit.` : `At or over the ${rule.limit} year limit.` };
}

function demurrageLine(v: CheckInput['values'], rule: Rule): Line {
  const rate = numberIn(v.demurrage);
  const actual = rate != null ? `USD ${fmt(rate)} per day` : 'Demurrage rate not found';
  if (rule.limit == null) return { actual, result: 'hand', note: 'No demurrage limit is set by the admin. Check by hand.' };
  if (rate == null) return { actual, result: 'hand', note: 'The demurrage rate is not found. Check by hand.' };
  const ok = rate <= rule.limit;
  return { actual, result: ok ? 'pass' : 'flag', note: ok ? `At or below USD ${fmt(rule.limit)} per day.` : `Above USD ${fmt(rule.limit)} per day.` };
}

/** Runs every rule that is switched on; returns one line per rule in the admin's order. */
export function vesselChecks(input: CheckInput, rules: Rule[], lists: Lists): CheckResult[] {
  const v = input.values;
  const judge = parseDay(input.judgeDate);
  const lines: Record<string, (r: Rule) => Line> = {
    imo: () => imoLine(v),
    capacity: () => capacityLine(v, input.qtyMt, input.tolPct),
    insurance: () => insuranceLine(v, judge, input.judgeLabel, input.judgeDate),
    class: () => classLine(v, lists),
    age: (r) => ageLine(v, r, input.year),
    demurrage: (r) => demurrageLine(v, r),
  };
  return rules.filter((r) => r.on && lines[r.id]).map((r) => ({
    id: r.id, name: r.name, crit: ruleText(r),
    ...lines[r.id](r),
  }));
}

/** The rule in words. A rule with a limit that is not set reads as "No limit is set. Check by hand." */
export function ruleText(r: Rule): string {
  if (/\{limit\}/.test(r.crit) && r.limit == null) return 'No limit is set. Every vessel is checked by hand on this line.';
  return r.crit.replace(/\{limit\}/g, r.limit == null ? '' : fmt(r.limit)).replace(/\{max\}/g, r.max == null ? '' : fmt(r.max)).replace(/ While no limit is set, check by hand\./, '');
}
