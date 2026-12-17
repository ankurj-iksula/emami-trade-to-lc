// Purpose: mock store and commands for step 4: the financing request, bank lines, RFQs, quotes
// and the two-person approval of the allocation. Mirrors the backend rules:
//   - one financing request per contract and vessel, made by the system when the vessel is approved (Q-S4-A01-1)
//   - banks come from the Bank Master issuing banks only, never free text (S4-F01)
//   - the bank lines total must be within the contract quantity plus or minus tolerance (Q9)
//   - an RFQ needs the bank's RFQ template and contact email (Q-S4-M01-1); it is sent only by sendRfq,
//     which the screen calls after the user has seen the email (D17)
//   - quote values are proposals Treasury confirms or edits; each edit keeps the value in the reply (Q-S4-A04-2)
//   - no approval with a missing quote, a missing funding code or a passed validity date (Q-S4-F03-1, Q-S4-F08-1)
//   - a different user approves (Q-S4-A06-1); reopening puts LC drafts on hold (Q-S4-A07-1)
// Errors: ApiError with a sentence the user can act on (400 for bad input, 409 for a rule).
import { ApiError } from '../contract';
import { qtyBand } from '../domain';
import type { AuditEntry, Bank, Financing, Mail, Quote, QuoteKey, TradeDetail } from '../types';
import { approvedVessel } from './area123';
import { holdPacks, packsOf } from './area5';
import { financing as seed, financingAudit } from './seedFinancing';
import { advance, db, find, log, me, nowStamp, type Handlers } from './state';

const clone = <T,>(v: T): T => structuredClone(v);
const fmt = (n: number) => n.toLocaleString('en-US');

/** Labels used in the audit trail for each quote value. */
export const QUOTE_LABEL: Record<QuoteKey, string> = {
  fundingCode: 'funding code', confPct: 'confirmation cost (% per year)', tenorDays: 'tenor (days)', marginPct: 'margin (%)',
  refRate: 'reference rate', validUntil: 'valid until', remarks: 'remarks',
};

// ---- Store ---------------------------------------------------------------------------------

let store: Record<string, Financing> | null = null;

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
/** '17 Dec 2026 09:15' as a sortable number; 0 when it cannot be read. */
function stampValue(s: string) {
  const m = /^(\d{1,2}) (\w{3}) (\d{4})(?: (\d{2}):(\d{2}))?/.exec(s);
  if (!m) return 0;
  return Date.UTC(+m[3], MONTHS.indexOf(m[2]), +m[1], +(m[4] ?? 0), +(m[5] ?? 0));
}
/** Puts a demo audit line at its place in time (the log is newest first). */
function placeAudit(e: AuditEntry) {
  if (db.audit.some((a) => a.t === e.t && a.what === e.what && a.ref === e.ref)) return;
  const v = stampValue(e.t);
  const i = db.audit.findIndex((a) => stampValue(a.t) < v);
  if (i < 0) db.audit.push(e); else db.audit.splice(i, 0, e);
}
const domain = (email: string) => email.split('@')[1]?.toLowerCase() ?? '';

/** The RFQ emails and bank replies of the demo requests, so "Open email" shows a real mailbox item. */
function linkDemoMails(id: string, f: Financing) {
  for (const b of f.banks) {
    const bank = find.bank(b);
    if (f.rfqSentAt[b] && !f.rfqMail[b]) {
      const found = db.mails.find((m) => m.box === 'out' && m.trade === id && m.from === bank.email);
      if (found) f.rfqMail[b] = found.id;
      else {
        const mail = rfqMail(id, bank, f.rfqSentAt[b], { subject: `RFQ: ${id} - contract ${f.contractNo ?? ''} - ${fmt(f.alloc[b] ?? 0)} MT`, body: 'RFQ sent from the trade mailbox using the RFQ to bank template.' });
        db.mails.push(mail); f.rfqMail[b] = mail.id;
      }
    }
    const q = f.quotes[b];
    if (q && q.source !== 'hand' && !q.mailId) {
      const found = db.mails.find((m) => m.box === 'in' && m.trade === id && m.type === 'quote' && domain(m.from) === domain(bank.email));
      if (found) q.mailId = found.id;
      else {
        const mail: Mail = {
          id: `fin-in-${id}-${b}`, box: 'in', from: bank.email, name: bank.name, subject: `RE: RFQ ${id} - contract ${f.contractNo ?? ''} - quote`, type: 'quote', confidence: 94,
          time: q.receivedAt, trade: id, step: 4, state: 'done', unread: false, linkState: 'auto', bank: b,
          body: `Dear Treasury team,\n\nPlease find our terms for your RFQ ${q.source === 'email' ? 'below' : 'in the attached letter'}.\n\nRegards,\n${bank.name}, Trade Finance`,
          file: q.source === 'email' ? null : `${bank.short}_quote_${id}.pdf`, size: q.source === 'email' ? null : '210 KB, 1 page', scanned: q.source === 'scanned',
        };
        db.mails.push(mail); q.mailId = mail.id;
      }
    }
  }
}

function S(): Record<string, Financing> {
  if (store) return store;
  store = clone(seed);
  for (const [id, f] of Object.entries(store)) { if (find.trade(id)) linkDemoMails(id, f); }
  for (const e of financingAudit) if (find.trade(e.ref)) placeAudit(clone(e));
  return store;
}

function rfqMail(id: string, bank: Bank, at: string, email: { subject: string; body: string }): Mail {
  return {
    id: `fin-out-${id}-${bank.id}-${db.mails.length + 1}`, box: 'out', from: bank.email, name: `To: ${bank.name}`, subject: email.subject, type: 'quote', confidence: 100,
    time: at, trade: id, step: 4, state: 'done', unread: false, kind: 'RFQ sent by the system', body: email.body, linkState: 'confirmed', bank: bank.id,
  };
}

// ---- Exports used by the other areas ------------------------------------------------------

/** The step 4 part of a trade's detail. */
export function detail4(id: string): Pick<TradeDetail, 'financing'> {
  const f = S()[id];
  return { financing: f ? clone(f) : null };
}
/** The trade's financing request, if one exists. */
export function financingOf(id: string): Financing | undefined { return S()[id]; }

/** Creates the financing request when the vessel is approved (Q-S4-A01-1), logged as System. One per contract and vessel. */
export function createFinancing(id: string): void {
  const t = find.trade(id);
  if (!t) return;
  const vessel = approvedVessel(id)?.name ?? find.vessel(t.vessel)?.name ?? null;
  // One request per contract and vessel: approving the same vessel again makes no second request.
  if (S()[id]) return;
  S()[id] = {
    id: `FR-${id.replace(/^T-/, '')}`, contractNo: t.contractNo ?? null, vessel, createdAt: nowStamp(),
    banks: [], alloc: {}, status: 'open', returnReason: null, rfq: {}, rfqSentAt: {}, rfqMail: {}, quotes: {},
  };
  log(`Financing request created for contract ${t.contractNo ?? 'not recorded'}, vessel ${vessel ?? 'not recorded'}`, id, undefined, 'System');
}

/** Puts the financing request back to open after an earlier step is reopened. */
export function reopenFinancing(id: string, _reason: string): void {
  const f = S()[id];
  if (!f || f.status === 'open') return;
  f.status = 'open';
  f.approvedBy = undefined; f.approvedAt = undefined; f.submittedAt = undefined; f.preparedBy = undefined; f.returnReason = null;
}

// ---- Rules ---------------------------------------------------------------------------------

const today = () => new Date().toISOString().slice(0, 10);
export const isExpired = (q: Quote | null | undefined) => !!q?.validUntil && q.validUntil < today();
const bankName = (b: string) => find.bank(b)?.name ?? b;

/** Why the allocation cannot be submitted or approved yet; empty when it can. */
export function allocationProblems(id: string, f: Financing): string[] {
  const t = find.trade(id)!;
  const out: string[] = [];
  if (!f.banks.length) return ['Add at least one bank.'];
  const band = qtyBand(t);
  const total = f.banks.reduce((s, b) => s + (f.alloc[b] ?? 0), 0);
  if (total < band.lo || total > band.hi) out.push(`The total is ${fmt(total)} MT. It must be between ${fmt(band.lo)} and ${fmt(band.hi)} MT.`);
  for (const b of f.banks) {
    const q = f.quotes[b];
    if (!(f.alloc[b] > 0)) out.push(`${bankName(b)} has no quantity. Enter a quantity or remove the bank.`);
    if (!q) { out.push(`${bankName(b)} has no quote. Wait for the reply or type the quote by hand.`); continue; }
    if (!q.fundingCode?.trim()) out.push(`${bankName(b)} has no funding code.`);
    if (isExpired(q)) out.push(`The ${bankName(b)} quote is past its validity date. Record a new quote or a validity extension from the bank.`);
  }
  return out;
}

function open(id: string) {
  const f = S()[id];
  if (!f) throw new ApiError('There is no financing request for this trade yet. It is made when the vessel is approved.', 409);
  return f;
}
function editable(id: string) {
  const f = open(id);
  if (f.status === 'submitted') throw new ApiError('The allocation is waiting for approval. Ask the approver to return it before you change it.', 409);
  if (f.status === 'approved') throw new ApiError('The allocation is approved. Reopen it with a reason before you change it.', 409);
  return f;
}
function inAllocation(f: Financing, bank: string) {
  if (!f.banks.includes(bank)) throw new ApiError('This bank is not on the allocation.', 409);
  return find.bank(bank);
}

/** What is missing in the Bank Master for an RFQ to this bank (Q-S4-M01-1); empty when it can be sent. */
export function rfqMissing(bank: Bank): string[] {
  const out: string[] = [];
  if (!bank.rfqTemplateId || !db.templates.some((t) => t.id === bank.rfqTemplateId)) out.push('RFQ email template');
  if (!bank.email?.trim()) out.push('contact email');
  return out;
}

function parseQuote(key: QuoteKey, raw: string | null): string | number | null {
  const v = raw?.trim() ?? '';
  if (!v) return null;
  switch (key) {
    case 'confPct': case 'marginPct': {
      const n = Number(v.replace('%', ''));
      if (!Number.isFinite(n) || n < 0 || n >= 100) throw new ApiError(`Enter the ${key === 'confPct' ? 'confirmation cost' : 'margin'} as a percent, for example 0.45.`, 400);
      return n;
    }
    case 'tenorDays': {
      const n = Number(v);
      if (!Number.isInteger(n) || n <= 0 || n > 1000) throw new ApiError('Enter the tenor as a whole number of days, for example 180.', 400);
      return n;
    }
    case 'validUntil':
      if (!/^\d{4}-\d{2}-\d{2}$/.test(v) || Number.isNaN(Date.parse(v))) throw new ApiError('Enter the validity date as a date.', 400);
      return v;
    default:
      if (v.length > (key === 'remarks' ? 500 : 80)) throw new ApiError('This value is too long.', 400);
      return v;
  }
}
const asText = (v: unknown) => (v == null || v === '' ? null : String(v));

// ---- Handlers ------------------------------------------------------------------------------

export const h4: Partial<Handlers> = {
  addAllocationBank: (id, a) => {
    const f = editable(id);
    const bank = db.banks.find((b) => b.id === a.bank);
    if (!bank) throw new ApiError('Choose a bank from the Bank Master.', 400);
    if (bank.role !== 'Issuing') throw new ApiError(`${bank.name} is not an issuing bank in the Bank Master. Only issuing banks can take a share of the allocation.`, 400);
    if (f.banks.includes(bank.id)) throw new ApiError(`${bank.name} is already on the allocation.`, 409);
    f.banks.push(bank.id); f.alloc[bank.id] = 0; f.rfq[bank.id] = 'none'; f.quotes[bank.id] = null;
    log(`Added ${bank.name} to the allocation`, id);
  },
  removeAllocationBank: (id, a) => {
    const f = editable(id);
    const bank = inAllocation(f, a.bank);
    const qty = f.alloc[bank.id] ?? 0;
    f.banks = f.banks.filter((b) => b !== bank.id);
    delete f.alloc[bank.id]; delete f.rfq[bank.id]; delete f.quotes[bank.id]; delete f.rfqSentAt[bank.id]; delete f.rfqMail[bank.id];
    log(`Removed ${bank.name} from the allocation`, id, { field: `${bank.name} allocated quantity (MT)`, from: String(qty), to: null });
  },
  setAllocation: (id, a) => {
    const f = editable(id);
    const bank = inAllocation(f, a.bank);
    if (!Number.isFinite(a.qty) || a.qty < 0 || !Number.isInteger(a.qty)) throw new ApiError('Enter the quantity as a whole number of MT, for example 1500.', 400);
    const from = f.alloc[bank.id] ?? 0;
    if (from === a.qty) return;
    f.alloc[bank.id] = a.qty;
    const q = f.quotes[bank.id];
    if (q && f.rfq[bank.id] !== 'none') q.qtyChanged = true;
    log(`Changed the allocation for ${bank.name}`, id, { field: `${bank.name} allocated quantity (MT)`, from: String(from), to: String(a.qty) });
  },
  sendRfq: (id, a) => {
    const f = editable(id);
    const bank = inAllocation(f, a.bank);
    const missing = rfqMissing(bank);
    if (missing.length) throw new ApiError(`The RFQ cannot be sent. The Bank Master has no ${missing.join(' and no ')} for ${bank.name}. Ask the administrator to add it.`, 409);
    if (!(f.alloc[bank.id] > 0)) throw new ApiError(`Enter a quantity for ${bank.name} before you send the RFQ.`, 409);
    const to = a.email.to.trim();
    if (!/^[^\s@,]+@[^\s@,]+\.[^\s@,]+$/.test(to)) throw new ApiError('Enter one valid email address in To.', 400);
    if (!a.email.subject.trim()) throw new ApiError('Enter a subject.', 400);
    const at = nowStamp();
    const mail = rfqMail(id, { ...bank, email: to }, at, a.email);
    db.mails.push(mail);
    f.rfq[bank.id] = 'sent'; f.rfqSentAt[bank.id] = at; f.rfqMail[bank.id] = mail.id;
    const q = f.quotes[bank.id];
    if (q) q.qtyChanged = false;
    log(`RFQ sent to ${bank.name} (${to})`, id);
  },
  editQuote: (id, a) => {
    const f = editable(id);
    const bank = inAllocation(f, a.bank);
    const value = parseQuote(a.key, a.value);
    let q = f.quotes[bank.id];
    if (!q) {
      if (value == null) return;
      q = { bank: bank.id, source: 'hand', mailId: null, receivedAt: nowStamp(), fundingCode: null, confPct: null, tenorDays: null, marginPct: null, refRate: null, validUntil: null, remarks: null, edits: {} };
      f.quotes[bank.id] = q;
      log(`Started a quote typed by hand for ${bank.name}`, id);
    }
    const from = asText(q[a.key]);
    const to = asText(value);
    if (from === to) return;
    (q as unknown as Record<QuoteKey, unknown>)[a.key] = value;
    if (q.source !== 'hand') {
      const first = q.edits[a.key];
      const original = first ? first.from : from;
      if (original === to) delete q.edits[a.key];
      else q.edits[a.key] = { from: original, by: me().name, at: nowStamp() };
    }
    log(q.source === 'hand' ? `Typed the ${bank.name} quote by hand` : `Edited the ${bank.name} quote`, id, { field: `${bank.name} ${QUOTE_LABEL[a.key]}`, from, to });
  },
  submitAllocation: (id) => {
    const f = editable(id);
    const problems = allocationProblems(id, f);
    if (problems.length) throw new ApiError(`The allocation cannot be submitted yet. ${problems.join(' ')}`, 409);
    f.status = 'submitted'; f.preparedBy = me().name; f.submittedAt = nowStamp(); f.returnReason = null;
    log(`Submitted the allocation for approval: ${f.banks.map((b) => `${find.bank(b).short} ${fmt(f.alloc[b])} MT`).join(', ')}`, id);
  },
  approveAllocation: (id) => {
    const f = open(id);
    if (f.status !== 'submitted') throw new ApiError(f.status === 'approved' ? 'The allocation is already approved.' : 'Submit the allocation for approval first.', 409);
    if (f.preparedBy === me().name) throw new ApiError('You submitted this allocation. A different user with change rights on financing must approve it.', 409);
    const problems = allocationProblems(id, f);
    if (problems.length) throw new ApiError(`The allocation cannot be approved. ${problems.join(' ')} Return it with a reason so it can be corrected.`, 409);
    f.status = 'approved'; f.approvedBy = me().name; f.approvedAt = nowStamp();
    const t = find.trade(id)!;
    if (t.status[4] === 'active') advance(id, 4, `Allocation approved by ${me().name}`);
    else log(`Allocation approved by ${me().name}`, id);
  },
  returnAllocation: (id, a) => {
    const f = open(id);
    if (!a.reason.trim()) throw new ApiError('Give a reason.', 400);
    if (f.status !== 'submitted') throw new ApiError('Only an allocation waiting for approval can be returned.', 409);
    if (f.preparedBy === me().name) throw new ApiError('You submitted this allocation. A different user returns it.', 409);
    f.status = 'open'; f.returnReason = a.reason.trim();
    log(`Returned the allocation: ${a.reason.trim()}`, id);
  },
  reopenAllocation: (id, a) => {
    const f = open(id);
    if (!a.reason.trim()) throw new ApiError('Give a reason.', 400);
    if (f.status !== 'approved') throw new ApiError('Only an approved allocation can be reopened.', 409);
    f.status = 'open'; f.approvedBy = undefined; f.approvedAt = undefined; f.preparedBy = undefined; f.submittedAt = undefined; f.returnReason = null;
    const t = find.trade(id)!;
    delete t.status[5];
    t.status[4] = 'active'; t.current = 4;
    if (packsOf(id).length) holdPacks(id, `Allocation reopened: ${a.reason.trim()}`);
    log(`Reopened the allocation: ${a.reason.trim()}`, id);
  },
};
