// Purpose: test store and commands for the LC plan and step 4: the LC lines, their link to a trade, the questions
// of a new plan version, the funding quote in three parts, the go-ahead of finance and the bank questions.
// Rules follow docs/api/LC_PLAN_API.md: a line can change until it is with the bank, and a change takes away
// what is no longer right (quote, go-ahead, LC documents). Rates show only to users who may view financing.
// Called by state.ts, actions.ts, adapter.ts, area5.ts, area123.ts and mis.ts through the exports below.
import { ApiError, type LineChanges, type PlanAction } from '@/api/contract';
import { byRef, qtyBand } from '@/api/domain';
import type { BankMail, FundingQuote, LineState, LineTotals, PartKey, Payment, Plan, PlanColumns, PlanLine, PlanLineDetail, QuoteCheck, QuoteRequest, TradeDetail } from '@/api/types';
import { approvedVessel, detail123 } from './area123';
import { issuedNo, lineMoved, lineTermsChanged, syncLcs } from './area5';
import * as S from './seedPlan';
import type { RawLine } from './seedPlan';
import { advance, canEdit, db, find, log, me, nowStamp, type Handlers } from './state';

const copy = <T,>(v: T): T => structuredClone(v);
const store = { lines: copy(S.lines), versions: copy(S.versions), changes: copy(S.changes), columns: copy(S.columns) as typeof S.columns | null, asks: copy(S.asks) };
/** The last quote request of each trade, with the time it was sent. */
const requests: Record<string, string> = { 'T-208': '2025-08-25T18:30', 'T-216': '2025-08-25T18:30', 'T-223': '2025-08-25T18:30' };
queueMicrotask(() => db.audit.push(...S.planAudit));

const PARTS: [PartKey, string][] = [['conf', 'confirmation'], ['interim', 'interim funding'], ['ra', 'RA funding']];
const need = (ok: unknown, message: string, status = 409, code = '') => { if (!ok) throw new ApiError(message, status, code); };
const today = () => '2025-08-26';
const stampIso = () => `2025-08-26T${nowStamp().slice(-5)}`;
const day = (iso: string | null) => (iso ? `${iso.slice(8, 10)} ${['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'][+iso.slice(5, 7) - 1]} ${iso.slice(0, 4)}` : 'empty');
const mt = (n: number | null) => (n == null ? 'empty' : `${n.toLocaleString('en-US')} MT`);
const finView = () => me().access.financing !== 'none';

// ---- Read models -----------------------------------------------------------------------------

const rawOf = (id: string): RawLine => { const l = store.lines.find((x) => x.id === id); need(l, 'This LC line was not found.', 404); return l!; };
/** The trade's LC lines, for step 5 and the MIS. */
export const linesOf = (trade: string): RawLine[] => store.lines.filter((l) => l.trade === trade);
export const rawLine = (id: string) => store.lines.find((l) => l.id === id);
export const valueOf = (l: RawLine) => (l.qty == null || l.rate == null ? null : Math.round(l.qty * l.rate * 100) / 100);
const locked = (l: RawLine) => !!l.givenOn || !!issuedNo(l.id);
const supplierId = (l: RawLine) => (l.trade ? find.trade(l.trade)?.supplier ?? null : null) ?? l.supplier;
const payText = (p: RawLine['payment']): string => (p.kind === 'cad' ? 'CAD' : p.kind === 'sight' ? 'At sight' : p.kind === 'usance' ? `Usance ${p.days} days` : '');

function vesselsOf(trade: string | null): { id: string; name: string }[] {
  if (!trade) return [];
  return detail123(trade).nominations.filter((n) => n.status !== 'notAccepted' && n.status !== 'substituted' && n.vesselName).map((n) => ({ id: n.id, name: n.vesselName }));
}
const vesselName = (l: RawLine) => { const v = vesselsOf(l.trade); return l.trade ? (v.find((x) => x.name === l.vessel) ?? (v.length === 1 ? v[0] : undefined))?.name ?? null : l.vessel; };

const missingOf = (l: RawLine): string[] => ([['trade', l.trade], ['vessel', vesselName(l)], ['quantity', l.qty], ['rate', l.rate], ['LC bank', l.bank], ['payment type', l.payment.kind]] as const).filter(([, v]) => !v).map(([k]) => k);
function stateOf(l: RawLine): LineState {
  if (issuedNo(l.id)) return 'issued';
  if (l.givenOn) return 'given';
  if (!l.trade) return 'free';
  if (l.payment.kind === 'cad') return 'cad';
  if (missingOf(l).length) return 'missing';
  return !l.quote ? 'quote' : l.quote.goAhead ? 'ready' : 'goAhead';
}
const toCheck = (l: RawLine): QuoteCheck[] => [...PARTS.map(([k]) => k).filter((k) => { const p = l.quote?.parts[k]; return !!p && !p.checked && p.confidence != null && p.confidence < 80; }), ...(l.quote?.check ?? [])];
const CHECK_NAME: Record<QuoteCheck, string> = { conf: 'confirmation', interim: 'interim funding', ra: 'RA funding', validUntil: 'the end date', match: 'the LC line' };

/** Rates, emails and files of the quote only for users who may view financing. */
function quoteView(l: RawLine): FundingQuote | null {
  const q = l.quote; if (!q) return null;
  const fin = finView(), p = (k: PartKey) => { const x = q.parts[k]; return x ? { ...x, rate: fin ? x.rate : null } : null; };
  return {
    conf: p('conf'), interim: p('interim'), ra: p('ra'), validUntil: q.validUntil, fundingCode: fin ? q.fundingCode : null, source: q.source, mailId: fin ? q.mailId : null, newerMailId: fin ? q.newerMailId : null,
    receivedAt: q.receivedAt, by: q.by, toCheck: toCheck(l), doubts: fin && !q.goAhead ? q.doubts ?? [] : [], endsBeforeLcDate: !!q.validUntil && !!l.date && q.validUntil < l.date, expired: !!q.validUntil && q.validUntil < today(), goAhead: q.goAhead, costStatement: fin ? q.costStatement : null,
  };
}

export function lineView(l: RawLine): PlanLine {
  const t = l.trade ? find.trade(l.trade) : undefined, vs = vesselsOf(l.trade), name = vesselName(l);
  return {
    id: l.id, name: l.name, trade: l.trade, tradeName: t ? t.contractNo ?? t.tc : null, vessel: name, nomination: vs.find((v) => v.name === name)?.id ?? null, vesselChoices: vs.length > 1 ? vs : [],
    bank: l.bank, bankText: l.bankText, supplier: supplierId(l), supplierText: l.supplierText, commodity: l.commodity, commodityText: l.commodityText, date: l.date, qty: l.qty, rate: l.rate, value: valueOf(l), currency: l.currency,
    payment: { ...l.payment, text: payText(l.payment) } as Payment, state: stateOf(l), waitingFor: stateOf(l) === 'missing' ? missingOf(l) : [], locked: locked(l), givenOn: l.givenOn, lcNo: issuedNo(l.id),
    changedBy: l.changedBy, fromVersion: l.fromVersion, quote: quoteView(l),
  };
}

export function plan(): Plan {
  need(me().access.lc_plan !== 'none', 'You do not have access to view this.', 403);
  return { versions: store.versions, lines: [...store.lines].sort((a, b) => (a.date ?? '9').localeCompare(b.date ?? '9')).map((l) => lineView(l)), changes: store.changes, openQuestions: store.changes.filter((c) => c.question).length, columns: store.columns };
}
/** The columns of the version in use, to correct a wrong choice. */
export function planColumns(version: string): PlanColumns {
  need(canEdit('go_ahead'), 'Only Treasury and Finance work with the plan files.', 403);
  const v = store.versions.find((x) => x.id === version);
  need(v?.status === 'inUse', 'Only the version in use can be corrected.');
  return { ...copy(S.columnsInUse), version, file: v!.file ?? '' };
}
export const planLine = (id: string): PlanLineDetail => ({ ...lineView(rawOf(id)), history: rawOf(id).history });

export function totals(trade: string): LineTotals {
  const t = find.trade(trade)!, total = linesOf(trade).reduce((n, l) => n + (l.qty ?? 0), 0);
  if (t.qty == null) return { total, low: null, high: null, ok: false, text: 'The contract quantity is not known yet.' };
  const { lo, hi } = qtyBand(t);
  const ok = total >= lo && total <= hi;
  return { total, low: lo, high: hi, ok, text: ok ? null : `The LC lines total ${mt(total)}. They must total ${lo.toLocaleString('en-US')} to ${mt(hi)}.` };
}
const waiting = (trade: string) => linesOf(trade).filter((l) => l.payment.kind !== 'cad' && !l.quote?.goAhead);
function reasons(trade: string): string[] {
  if (!linesOf(trade).length) return ['No LC line is linked to this trade yet.'];
  const sum = totals(trade), w = waiting(trade);
  return [...(sum.text ? [sum.text] : []), ...(w.length ? [`The finance go-ahead is missing for ${w.map((l) => l.name).join(', ')}.`] : [])];
}

function request(trade: string): QuoteRequest | null {
  const ls = linesOf(trade).filter((l) => l.payment.kind !== 'cad' && !missingOf(l).length);
  if (!ls.length || !finView() || db.company.askBanks) return null;
  const t = find.trade(trade)!, to = db.company.financeEmail;
  const body = ls.map((l) => [`LC line: ${l.name}`, `LC opening bank: ${find.bank(l.bank!).name}`, `Amount up to: USD ${(valueOf(l) ?? 0).toLocaleString('en-US')}`, `Quantity: ${mt(l.qty)}`, `Payment: ${payText(l.payment)}`, `Vessel: ${vesselName(l)}`, `LC date: ${day(l.date)}`, 'Confirmation (bank and rate):', 'Interim funding (bank and rate):', 'RA funding (bank and rate):', 'Valid until:'].join('\n')).join('\n\n');
  return { to, subject: `Quote request: ${t.contractNo ?? t.id}, ${byRef(db.suppliers, t.supplier)?.name ?? t.supplier}`, body: `Dear finance team,\n\nPlease get a funding quote for the LC lines below.\n\n${body}\n\nPlease reply to this email with the bank and the rate of each part, and until when the quote is valid.\n\nRegards,\nTrade to LC`,
    lines: ls.map((l) => l.id), sentAt: to ? requests[trade] ?? stampIso() : null, problem: to ? null : 'Enter the email address of finance in the company settings.' };
}

const lineText = (l: RawLine) => [`LC line: ${l.name}`, `LC opening bank: ${find.bank(l.bank!).name}`, `Amount up to: ${l.currency} ${(valueOf(l) ?? 0).toLocaleString('en-US')}`, `Quantity: ${mt(l.qty)}`, `Payment: ${payText(l.payment)}`, `Vessel: ${vesselName(l)}`, `LC date: ${day(l.date)}`].join('\n');
/** The quote request to each bank, with {lines} and {parts} still to fill. */
function bankMails(trade: string): BankMail[] {
  const t = find.trade(trade)!;
  return db.banks.filter((b) => b.role !== 'Reimbursing').map((b) => {
    const tpl = db.templates.find((x) => x.id === `rfq_bank_${b.id}`) ?? db.templates.find((x) => x.id === b.rfqTemplateId);
    const vals: Record<string, string> = { contract: t.contractNo ?? t.id, supplier: byRef(db.suppliers, t.supplier)?.name ?? t.supplier, bank: b.name, commodity: byRef(db.commodities, t.commodity)?.name ?? t.commodity };
    const fill = (x: string) => x.replace(/\{(\w+)\}/g, (all, k: string) => vals[k] ?? all);
    return { bank: b.id, to: b.email, subject: tpl ? fill(tpl.subject) : '', body: tpl ? fill(tpl.body) : '', problem: !b.email ? 'It has no email address in the bank master.' : !tpl ? 'Its quote request template is not chosen in the bank master.' : null };
  });
}
function bankAsks(id: string, mine: RawLine[]): TradeDetail['bankAsks'] {
  if (!finView() || !db.company.askBanks) return { on: false, texts: {}, banks: [], asks: [] };
  const open = mine.filter((l) => l.payment.kind !== 'cad' && !missingOf(l).length && !locked(l));
  return { on: true, texts: Object.fromEntries(open.map((l) => [l.id, lineText(l)])), banks: bankMails(id), asks: store.asks.filter((a) => mine.some((l) => l.id === a.line && !l.quote?.goAhead)) };
}

export function detail4(id: string): Pick<TradeDetail, 'lines' | 'suggestedLines' | 'lineTotals' | 'financing' | 'quoteRequest' | 'bankAsks'> {
  const t = find.trade(id)!, mine = linesOf(id), why = reasons(id);
  const fits = store.lines.filter((l) => !l.trade && l.supplier === t.supplier && (!l.commodity || l.commodity === t.commodity));
  return {
    lines: mine.map((l) => lineView(l)), suggestedLines: fits.map((l) => lineView(l)), lineTotals: totals(id), financing: { ready: !why.length, reasons: why }, quoteRequest: request(id),
    bankAsks: bankAsks(id, mine),
  };
}

// ---- Changes -----------------------------------------------------------------------------------

function note(l: RawLine, what: string, edit?: { field: string; from: string | null; to: string | null }) {
  l.history.unshift({ t: stampIso(), who: me().name, what: edit ? `${what}: ${edit.from ?? 'empty'} to ${edit.to ?? 'empty'}` : what });
  log(`${l.name}: ${what}`, l.trade ?? 'LC plan', edit);
}
/** A changed line opens a completed step 4 again. */
function reopen(trade: string | null) {
  const t = trade ? find.trade(trade) : undefined;
  if (t && t.status[4] === 'done' && reasons(t.id).length) { delete t.status[5]; t.status[4] = 'active'; t.current = 4; log('Financing is open again, because an LC line changed', t.id, undefined, 'System'); }
}

/** What the go-ahead was given for. */
const terms = (l: RawLine) => ({ supplier: byRef(db.suppliers, supplierId(l))?.name ?? l.supplierText ?? 'not known', 'LC bank': l.bank ? find.bank(l.bank).name : l.bankText ?? 'not known', amount: valueOf(l) == null ? 'not known' : `${l.currency} ${valueOf(l)!.toLocaleString('en-US')}`, payment: payText(l.payment) || 'not known', commodity: byRef(db.commodities, l.commodity)?.code ?? l.commodityText ?? 'not known' });
/** 409 QUOTE_DIFFERS names each difference, until the user confirms (D42). True: the quote keeps its go-ahead. */
function fits(was: ReturnType<typeof terms>, name: string, now: ReturnType<typeof terms>, confirm?: boolean): boolean {
  const diff = (Object.keys(was) as (keyof typeof was)[]).filter((k) => was[k] !== now[k]).map((k) => `${k}: ${was[k]}, now ${now[k]}`);
  need(!diff.length || confirm, `The approved quote of ${name} was given for other values. ${diff.map((x) => `${x[0].toUpperCase()}${x.slice(1)}.`).join(' ')}`, 409, 'QUOTE_DIFFERS');
  return !diff.length || canEdit('go_ahead');
}
/** The line as it would be on a trade, without changing it. */
const onTrade = (l: RawLine, trade: string | null | undefined, supplier?: string): RawLine => ({ ...l, trade: trade === undefined ? l.trade : trade, supplier: supplier ?? (trade ? find.trade(trade)?.supplier ?? l.supplier : l.supplier), supplierText: null });

function moveQuote(id: string, to: string, confirm?: boolean): string {
  const a = rawOf(id), b = rawOf(to);
  for (const l of [a, b]) need(!locked(l), `The LC application of ${l.name} was given to the bank. It cannot change now.`, 409, 'LINE_LOCKED');
  need(a.quote?.goAhead, `${a.name} has no approved quote.`); need(!b.quote?.goAhead, `${b.name} already has an approved quote.`);
  const keep = fits(terms(a), a.name, terms(b), confirm);
  b.quote = { ...a.quote!, goAhead: keep ? a.quote!.goAhead : null }; a.quote = null;
  for (const l of [a, b]) lineTermsChanged(l.id, 'The funding quote moved to another LC line.');
  note(a, `gave its approved quote to ${b.name}`); note(b, `got the approved quote of ${a.name}`);
  reopen(a.trade); reopen(b.trade);
  return `The quote of ${a.name} now belongs to ${b.name}.${keep ? '' : ' Finance must give the go-ahead again.'}`;
}

function change(l: RawLine, ch: LineChanges, confirm?: boolean): string[] {
  need(!locked(l), `The LC application of ${l.name} was given to the bank. It cannot change now.`);
  const was = { ...l }, before = valueOf(l), lost: string[] = [];
  const moves = (ch.trade !== undefined && ch.trade !== l.trade) || (ch.supplier !== undefined && ch.supplier !== l.supplier);
  if (moves && l.quote?.goAhead && !fits(terms(l), l.name, terms(onTrade(l, ch.trade, ch.supplier)), confirm)) { l.quote.goAhead = null; lost.push('Finance must give the go-ahead again.'); }
  const set = (field: string, from: string | null, to: string | null, put: () => void) => { if (from === to) return; put(); note(l, `changed ${field.toLowerCase()}`, { field: `${l.name} ${field.toLowerCase()}`, from, to }); };
  if (ch.trade !== undefined) set('Trade', l.trade, ch.trade, () => { l.trade = ch.trade ?? null; if (ch.trade) { const t = find.trade(ch.trade); need(t, 'Trade not found.', 404); l.supplier = t!.supplier; l.supplierText = null; } });
  if (ch.supplier !== undefined) { need(!l.trade, 'The supplier comes from the trade.'); set('Supplier', l.supplier, ch.supplier, () => { l.supplier = ch.supplier!; l.supplierText = null; }); }
  if (ch.bank !== undefined) { need(find.bank(ch.bank), 'Choose a bank of the Bank Master.', 400); set('LC bank', l.bank ? find.bank(l.bank).name : l.bankText, find.bank(ch.bank).name, () => { l.bank = ch.bank!; l.bankText = null; }); }
  if (ch.vessel !== undefined) { const v = vesselsOf(l.trade).find((x) => x.id === ch.vessel)?.name ?? ch.vessel; set('Vessel', l.vessel, v, () => { l.vessel = v; }); }
  if (ch.qty !== undefined) { need(ch.qty > 0, 'Enter the quantity as a number above zero.', 400); set('Quantity', mt(l.qty), mt(ch.qty), () => { l.qty = ch.qty!; }); }
  if (ch.rate !== undefined) { need(ch.rate > 0, 'Enter the rate as a number above zero.', 400); set('Rate', l.rate == null ? null : String(l.rate), String(ch.rate), () => { l.rate = ch.rate!; }); }
  if (ch.currency !== undefined) set('Currency', l.currency, ch.currency, () => { l.currency = ch.currency!; });
  if (ch.date !== undefined) set('LC date', day(l.date), day(ch.date), () => { l.date = ch.date!; });
  if (ch.payment !== undefined) set('Payment', payText(l.payment) || null, payText(ch.payment), () => { l.payment = { ...ch.payment! }; });
  l.changedBy = me().name;
  if (l.trade !== was.trade || l.supplier !== was.supplier) {
    if (lineMoved(l.id, was.trade)) lost.push('The LC draft was removed.');
  }
  if (l.bank !== was.bank || valueOf(l) !== before || l.currency !== was.currency || payText(l.payment) !== payText(was.payment)) {
    if (l.quote?.goAhead) { l.quote.goAhead = null; lost.push('Finance must give the go-ahead again.'); }
    if (lineTermsChanged(l.id, 'The LC line changed.')) lost.push('The LC documents must be made again.');
  } else if (l.date !== was.date && l.quote?.goAhead && l.quote.validUntil && l.date && l.quote.validUntil < l.date) { l.quote.goAhead = null; lost.push('Finance must give the go-ahead again.'); }
  else if (l.vessel !== was.vessel && lineTermsChanged(l.id, 'The vessel of the LC line changed.')) lost.push('The LC documents must be made again.');
  reopen(was.trade); reopen(l.trade);
  if (was.trade) syncLcs(was.trade);
  if (l.trade) syncLcs(l.trade);
  return lost;
}

function answer(id: string, yes: boolean): string {
  const c = store.changes.find((x) => x.id === id);
  need(c?.question, 'This question is already answered.');
  const l = rawOf(c!.line);
  if (c!.question === 'missing') { if (yes) { store.lines = store.lines.filter((x) => x.id !== l.id); log(`Removed ${l.name} from the LC plan`, 'LC plan'); } c!.result = yes ? 'Removed' : 'Kept'; }
  else if (c!.question === 'conflict') { if (yes) change(l, { qty: 1500 }); c!.result = yes ? 'Updated' : 'Not updated'; }
  else c!.result = yes ? 'Updated' : 'Not updated';
  c!.why = `Answered by ${me().name}`; c!.question = null;
  return `${c!.lineName} is answered.`;
}

export function planAction(a: PlanAction): Plan & { message?: string } {
  need(canEdit('lc_plan'), 'You do not have access to change this.', 403);
  let message: string | undefined;
  switch (a.type) {
    case 'changeLine': { const l = rawOf(a.line), lost = change(l, a.changes, a.confirm); message = [`${l.name} is saved.`, ...lost].join(' '); break; }
    case 'linkLines': { need(find.trade(a.trade), 'Trade not found.', 404); const ls = a.lines.map(rawOf); ls.filter((l) => l.quote?.goAhead).forEach((l) => fits(terms(l), l.name, terms(onTrade(l, a.trade)), a.confirm)); ls.forEach((l) => change(l, { trade: a.trade }, a.confirm)); message = `${ls.map((l) => l.name).join(', ')} linked to ${a.trade}.`; break; }
    case 'answerChange': message = answer(a.change, a.yes); break;
    case 'mapColumns': {
      need(canEdit('go_ahead'), 'Only Treasury and Finance work with the plan files.', 403);
      const now = store.versions.find((x) => x.id === a.version)!;
      if (now.status === 'inUse') { log(`Corrected the columns of ${now.file}`, 'LC plan'); message = `Version ${now.no} is read again with your columns.`; break; }
      need(store.columns?.version === a.version, 'This file is already read.');
      const gap = store.columns!.fields.filter((f) => f.needed && !a.columns[f.key]).map((f) => f.label);
      need(!gap.length, `Choose the column of: ${gap.join(', ')}.`, 400);
      store.columns = null; const v = store.versions.find((x) => x.id === a.version)!;
      store.versions.forEach((x) => { if (x.status === 'inUse') x.status = 'replaced'; }); Object.assign(v, { status: 'inUse', lines: store.lines.length });
      log(`Chose the columns of ${v.file}. The LC plan now uses version ${v.no}`, 'LC plan'); message = `The plan now uses version ${v.no}.`; break;
    }
    case 'moveQuote': message = moveQuote(a.line, a.to, a.confirm); break;
    case 'useVersion': {
      need(canEdit('go_ahead'), 'Only Treasury and Finance work with the plan files.', 403);
      const v = store.versions.find((x) => x.id === a.version); need(v?.canUse, 'This version cannot be used.');
      store.versions.forEach((x) => { if (x.status === 'inUse') x.status = 'replaced'; }); Object.assign(v!, { status: 'inUse', canUse: false, reason: null, lines: store.lines.length });
      log(`Put version ${v!.no} of the LC plan in use`, 'LC plan'); message = `The plan now uses version ${v!.no}.`; break;
    }
  }
  return { ...plan(), message };
}

// ---- Step 4 commands -----------------------------------------------------------------------------

const lineFor = (trade: string, id: string): RawLine => { const l = rawOf(id); need(l.trade === trade, 'This LC line was not found.', 404); return l; };
function openLine(trade: string, id: string): RawLine {
  const l = lineFor(trade, id);
  need(!locked(l), `The LC application of ${l.name} was given to the bank. It cannot change now.`);
  need(!l.quote?.goAhead, 'Finance gave the go-ahead for this quote. Take it back to change the quote.');
  return l;
}

export const h4: Partial<Handlers> = {
  saveQuote: (id, a) => {
    const l = openLine(id, a.line), used = PARTS.filter(([k]) => a.parts[k]);
    need(used.length, 'Fill in at least one part of the quote.', 400);
    for (const [k, n] of used) need(a.parts[k]!.bank && a.parts[k]!.rate, `Fill in both the bank and the rate of the ${n}.`, 400);
    const old = l.quote, left = (old?.check ?? []).filter((k) => !a.checked?.includes(k));
    const parts = Object.fromEntries(used.map(([k]) => { const p = a.parts[k]!, o = old?.parts[k], same = o && o.bank === p.bank && o.rate === p.rate; return [k, same ? { ...o, checked: o.checked || p.checked } : { ...p, confidence: null, checked: true }]; }));
    l.quote = { mailId: null, newerMailId: null, costStatement: null, goAhead: null, ...old, parts, check: left, doubts: left.includes('match') ? old?.doubts : [], validUntil: a.validUntil, fundingCode: a.fundingCode ?? null, source: old?.source ?? 'hand', receivedAt: old?.receivedAt ?? stampIso(), by: me().name };
    note(l, 'saved the funding quote');
  },
  giveGoAhead: (id, a) => {
    need(a.lines.length, 'Choose the LC lines for the go-ahead.', 400);
    const ls = a.lines.map((x) => lineFor(id, x));
    for (const l of ls) {
      const q = l.quote; need(q, `${l.name}: There is no funding quote yet.`);
      const check = toCheck(l); need(!check.length, `${l.name}: Check the values of: ${check.map((k) => CHECK_NAME[k]).join(', ')}.`);
      need(l.date, `${l.name}: Enter the LC date first.`);
      if (!q!.validUntil) continue;
      need(q!.validUntil! >= today(), `${l.name}: The quote ended on ${day(q!.validUntil)}. Get a new quote first.`);
      need(q!.validUntil! >= l.date!, `${l.name}: The quote ends on ${day(q!.validUntil)}, before the LC date.`);
    }
    for (const l of ls) { l.quote!.goAhead = { by: me().name, at: stampIso() }; note(l, 'finance gave the go-ahead'); }
  },
  takeBackGoAhead: (id, a) => { const l = lineFor(id, a.line); need(!locked(l), `The LC application of ${l.name} was given to the bank. It cannot change now.`); need(l.quote?.goAhead, `${l.name} has no go-ahead.`); l.quote!.goAhead = null; lineTermsChanged(l.id, 'Finance took the go-ahead back.'); note(l, 'finance took the go-ahead back'); reopen(id); },
  sendQuoteRequest: (id) => { need(!db.company.askBanks, 'The system asks the banks itself, so no request goes to finance.', 409, 'ASK_BANKS_ON'); need(linesOf(id).some((l) => stateOf(l) === 'quote'), 'No LC line of this trade waits for a funding quote.'); requests[id] = stampIso(); log('Asked finance again for the quote', id); },
  askGoAhead: (id) => { const ls = linesOf(id).filter((l) => stateOf(l) === 'goAhead'); need(ls.length, 'No LC line of this trade waits for the go-ahead.'); log(`Asked finance for the go-ahead of ${ls.map((l) => l.name).join(', ')}`, id); },
  setCostStatement: (id, a) => { const l = lineFor(id, a.line); need(l.quote, 'This LC line has no funding quote yet.', 404); l.quote!.costStatement = a.fileId ? { fileId: a.fileId, name: 'Cost statement' } : null; note(l, a.fileId ? 'attached the cost statement' : 'took the cost statement off'); },
  askBank: (id, a) => {
    need(db.company.askBanks, 'Finance gets the quote itself. Asking banks from the system is switched off.', 409, 'ASK_BANKS_OFF');
    const ls = a.lines.map((x) => openLine(id, x)); need(ls.length, 'Choose the LC lines to ask for.', 400); need(a.parts.length, 'Choose what to ask the bank for.', 400);
    for (const l of ls) {
      store.asks.push({ id: `ask-${store.asks.length + 1}`, line: l.id, bank: a.bank, parts: a.parts, state: 'sent', sentAt: stampIso(), failure: null, reply: null });
      note(l, `asked ${find.bank(a.bank).name} for a quote`);
    }
  },
  chooseReplies: (id, a) => {
    const l = openLine(id, a.line), got = PARTS.flatMap(([k]) => { const x = store.asks.find((y) => y.id === a.choices[k]); return x?.reply?.[k] ? [[k, x] as const] : []; });
    need(got.length, 'Choose a bank reply that has a rate for each part.', 400);
    const ends = got.map(([, x]) => x.reply!.validUntil).filter((x): x is string => !!x).sort();
    l.quote = { mailId: null, newerMailId: null, costStatement: null, goAhead: null, fundingCode: null, source: 'banks', by: me().name, receivedAt: stampIso(), validUntil: ends[0] ?? null, parts: Object.fromEntries(got.map(([k, x]) => [k, { bank: find.bank(x.bank).name, rate: x.reply![k]!, confidence: null, checked: true }])) };
    note(l, 'chose the funding quote from the bank replies');
  },
};

/** approveStep 4. */
export function completeFinancing(id: string) {
  const why = reasons(id);
  need(!why.length, why.join(' '));
  advance(id, 4, 'Financing completed');
}
/** A reopened step 1, 2 or 3 closes the later ones. The lines and their quotes stay. */
export const currentVessel = (id: string): string | null => approvedVessel(id)?.name ?? null;
