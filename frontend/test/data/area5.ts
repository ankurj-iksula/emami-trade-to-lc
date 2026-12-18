// Purpose: mock store and commands for step 5: one LC draft per allocated bank, field edits and
// declarations, the document set from the issuing bank's own templates, submit, approve or return
// by a second user (Q10), email of the approved pack with the time and the sender (Q-S5-X04-1) and the LC number typed after
// issue (Q12). Also the bank template uploads of the Bank Master and the LC register rows.
// Rules: every command checks its business rule and throws ApiError with a sentence the user can
// act on; every change writes one audit line, field edits with the old and the new value.
// Called by state.ts, actions.ts, adapter.ts, area4.ts and mis.ts through the exports below.
import { ApiError } from '@/api/contract';
import * as R from '@/api/rules/lc';
import type { Bank, BankTemplate, Declarations, Financing, Mail, Pack, TemplateKind } from '@/api/types';
import { approvedVessel, contractTerms } from './area123';
import { financingOf } from './area4';
import { packAudit, packs as seedPacks } from './seedPacks';
import { db, find, log, me, nowStamp, type Handlers } from './state';

// ---- Store -------------------------------------------------------------------------------

let store: Record<string, Pack[]> | null = null;
/** Packs whose approved quote had expired when the draft was made (Q-S5-F20-1). */
const quoteFlags = new Set<string>();
/** Earlier versions of replaced or removed bank templates, kept, never overwritten (Q-S5-A05-1). */
const templateHistory: Record<string, BankTemplate[]> = {};
let gen = 1;
let seq = 0;

function S(): Record<string, Pack[]> {
  if (store) return store;
  store = structuredClone(seedPacks);
  // Seeded audit lines go in time order among the others (newest first).
  for (const e of packAudit) {
    const at = Date.parse(e.t);
    const i = db.audit.findIndex((x) => Date.parse(x.t) < at);
    db.audit.splice(i < 0 ? db.audit.length : i, 0, { ...e });
  }
  for (const id of Object.keys(store)) {
    if (!find.trade(id)) continue;
    const fin = financingOf(id);
    for (const p of store[id]) if (fin) fromAllocation(id, p, fin);
    syncLcs(id);
  }
  return store;
}
// Start the store once every mock module has loaded, so the LC register shows the drafts at once.
queueMicrotask(() => { try { S(); } catch { /* the store starts on first use instead */ } });

const listOf = (id: string) => (S()[id] ??= []);
/** Today as a UTC date, the same way ISO dates such as "2025-09-09" are read. */
const today = () => Date.parse(R.dmyToIso(nowStamp().slice(0, 11)));
const bankShort = (id: string) => db.banks.find((b) => b.id === id)?.short ?? id.toUpperCase();
const plural = (n: number, w: string) => `${n} ${w}${n === 1 ? '' : 's'}`;

/** The contract price per MT: from the confirmed contract, else the trade record. */
function priceOf(id: string): number {
  return R.priceFromText(contractTerms(id).price) ?? find.trade(id)!.price ?? 0;
}

/** Takes quantity, amount, funding code, confirmation cost and tenor from the approved allocation. */
function fromAllocation(id: string, p: Pack, fin: Financing) {
  const qty = fin.alloc[p.bank];
  if (qty != null && qty > 0) {
    p.qty = qty;
    p.amount = Math.round(qty * priceOf(id) * 100) / 100;
    p.amountWords = R.amountInWords(p.amount);
  }
  const q = fin.quotes[p.bank];
  if (q?.fundingCode) p.fundingCode = q.fundingCode;
  if (q?.confPct != null) p.confPct = q.confPct;
  if (q?.tenorDays != null) p.tenorDays = q.tenorDays;
}

function fieldsOf(id: string, p: Pack) {
  const t = find.trade(id)!;
  const bank = db.banks.find((b) => b.id === p.bank);
  if (!bank) throw new ApiError('The issuing bank of this draft is no longer in the Bank Master.', 409);
  return R.swiftFields({ terms: contractTerms(id), contractNo: t.contractNo ?? null, pack: p, bank, supplier: find.supplier(t.supplier), banks: db.banks, vessel: approvedVessel(id) });
}

function quoteFlag(id: string, p: Pack): string | null {
  if (!quoteFlags.has(p.id)) return null;
  const q = financingOf(id)?.quotes[p.bank];
  const until = q?.validUntil ? Date.parse(q.validUntil) : NaN;
  if (Number.isFinite(until) && until >= today()) { quoteFlags.delete(p.id); return null; }
  return `The approved quote from ${bankShort(p.bank)} was no longer valid when this draft was made. Treasury must record that the bank confirmed the quote again, or approve a new quote, before this draft can be submitted.`;
}

/** The draft as the screen reads it: document states worked out and the quote flag shown. */
function view(id: string, p: Pack): Pack {
  let docs = p.docs;
  try { docs = R.docStates(p, fieldsOf(id, p)); } catch { /* bank removed: keep the stored states */ }
  return { ...p, docs, holdReason: p.state === 'draft' ? quoteFlag(id, p) : p.holdReason ?? null };
}

/** Keeps the trade's rows in the LC register in step with its drafts. */
function syncLcs(id: string) {
  const t = find.trade(id);
  if (!t) return;
  const list = store?.[id] ?? [];
  const ids = new Set(list.map((p) => p.id));
  const vessel = approvedVessel(id)?.name ?? null;
  const rows = list.map((p) => R.lcRow({ id, supplier: t.supplier, commodity: find.commodity(t.commodity)?.code ?? t.commodity, vessel }, p)).filter((x) => x != null);
  db.lcs = [...db.lcs.filter((l) => !(l.trade === id && ids.has(l.id))), ...rows];
}

/** New file ids for every generated document of the draft, after a change. */
function regen(p: Pack) {
  gen += 1;
  p.docs = p.docs.map((d) => (d.templateId ? { ...d, wordFileId: d.wordFileId?.replace(/-g\d+\./, `-g${gen}.`) ?? null, pdfFileId: d.pdfFileId?.replace(/-g\d+\./, `-g${gen}.`) ?? null } : d));
  p.generatedAt = nowStamp();
}

// ---- Exports used by other areas ---------------------------------------------------------

/** The step 5 part of a trade's detail. */
export function detail5(id: string): { packs: Pack[] } {
  return { packs: (S()[id] ?? []).map((p) => view(id, p)) };
}
/** The trade's LC drafts, including on hold and cancelled ones. */
export function packsOf(id: string): Pack[] {
  return (S()[id] ?? []).map((p) => view(id, p));
}
/** Puts every live draft of the trade on hold with a reason (allocation or vessel reopened, Q-S5-A03-1). */
export function holdPacks(id: string, reason: string): void {
  const held = (S()[id] ?? []).filter((p) => p.state === 'draft' || p.state === 'submitted' || p.state === 'approved');
  for (const p of held) { p.state = 'onHold'; p.holdReason = reason; }
  if (held.length) log(`Put ${plural(held.length, 'LC draft')} on hold: ${reason}`, id);
  syncLcs(id);
}
/** Whether the signed-in user has something to do on the trade's LC drafts (for "Needs your action"). */
export function lcNeedsMe(id: string): boolean {
  const name = me().name;
  return (S()[id] ?? []).some((p) => p.state === 'draft' || p.state === 'approved' || p.state === 'sent' || (p.state === 'submitted' && p.preparedBy !== name));
}

// ---- Commands ------------------------------------------------------------------------------

function livePack(id: string, bank: string): Pack {
  const p = listOf(id).find((x) => x.bank === bank && R.isLive(x));
  if (!p) throw new ApiError('There is no LC draft for this bank.', 404);
  return p;
}
function draftPack(id: string, bank: string): Pack {
  const p = livePack(id, bank);
  if (p.state === 'onHold') throw new ApiError(`This draft is on hold: ${p.holdReason ?? 'the allocation was reopened'}. It cannot be changed.`, 409);
  if (p.state === 'submitted') throw new ApiError('This draft waits for approval. It can be changed only after the approver returns it.', 409);
  if (p.state !== 'draft') throw new ApiError(`This draft is ${R.PACK_STATUS[p.state].toLowerCase()} and can no longer be changed.`, 409);
  return p;
}

/** Checks that apply before any draft is made: step open, contract confirmed, allocation approved, USD, supplier clauses. */
function assertCanMake(id: string): Financing {
  const t = find.trade(id)!;
  if (t.status[5] !== 'active') throw new ApiError('LC drafts can be made only while step 5 is open.', 409);
  if (t.contractStatus !== 'confirmed' || t.status[2] !== 'done') throw new ApiError('The contract is not confirmed yet. Approve the contract in step 2 first.', 409);
  const fin = financingOf(id);
  if (!fin || fin.status !== 'approved') throw new ApiError('The bank allocation is not approved yet. Treasury approves it in step 4.', 409);
  const cur = R.otherCurrency(contractTerms(id).price);
  if (cur) throw new ApiError(`The contract is priced in ${cur}. LCs are made in USD only, so this LC must be prepared outside the system.`, 409);
  const sup = find.supplier(t.supplier);
  if (!R.hasClauses(sup)) throw new ApiError(`${sup.name} has no documents required (46A) and no additional conditions (47A) in the Supplier Master. Ask the admin to add them, then create the LC drafts.`, 409);
  return fin;
}

/** Banks in the approved allocation that still need a draft, split by whether their templates are loaded. */
function candidates(id: string, fin: Financing, ignore: (p: Pack) => boolean) {
  const list = listOf(id);
  const need = fin.banks.filter((b) => (fin.alloc[b] ?? 0) > 0 && !list.some((p) => p.bank === b && R.isLive(p) && !ignore(p)));
  const ready = need.filter((b) => (db.banks.find((x) => x.id === b)?.templates.length ?? 0) > 0);
  return { ready, noTemplates: need.filter((b) => !ready.includes(b)) };
}

function makePacks(id: string, fin: Financing, banks: string[]): Pack[] {
  const list = listOf(id);
  const price = priceOf(id);
  return banks.map((b) => {
    const bank = db.banks.find((x) => x.id === b)!;
    const pid = `${id}-${b}-${list.filter((p) => p.bank === b).length + 1}`;
    const qty = fin.alloc[b] ?? 0;
    const amount = Math.round(qty * price * 100) / 100;
    const q = fin.quotes[b];
    const decl: Declarations = { fema: false, ogl: null, insuranceValue: null, policyFileId: null, expiry: null };
    const p: Pack = {
      id: pid, bank: b, state: 'draft', edits: {}, qty, amount, amountWords: R.amountInWords(amount),
      fundingCode: q?.fundingCode ?? null, confPct: q?.confPct ?? null, tenorDays: q?.tenorDays ?? null,
      declarations: decl, docs: R.buildDocs(pid, bank.templates, ++gen), generatedAt: nowStamp(), preparedBy: me().name,
      returnReason: null, holdReason: null, lcNo: null, issuedOn: null, sentAt: null, sentBy: null,
    };
    const until = q?.validUntil ? Date.parse(q.validUntil) : NaN;
    if (Number.isFinite(until) && until < today()) quoteFlags.add(pid);
    list.push(p);
    return p;
  });
}

function noTemplateText(banks: string[]) {
  const names = banks.map(bankShort).join(', ');
  return `${names} ${banks.length === 1 ? 'has' : 'have'} no document templates in the Bank Master`;
}

function logMade(id: string, made: Pack[], noTemplates: string[], what = 'Created') {
  log(`${what} ${plural(made.length, 'LC draft')}: ${made.map((p) => bankShort(p.bank)).join(', ')}`, id);
  for (const b of noTemplates) log(`No LC draft made for ${bankShort(b)}: the bank has no document templates in the Bank Master`, id);
}

const handlers: Partial<Handlers> = {
  createLc: (id) => {
    const fin = assertCanMake(id);
    const list = listOf(id);
    if (list.some((p) => p.state === 'onHold')) throw new ApiError('Some LC drafts are on hold. Use "Remake LC drafts" instead.', 409);
    const { ready, noTemplates } = candidates(id, fin, () => false);
    if (!ready.length && !noTemplates.length) throw new ApiError('LC drafts already exist for every bank in the allocation.', 409);
    if (!ready.length) throw new ApiError(`No LC draft was made. ${noTemplateText(noTemplates)}. Ask the admin to load them.`, 409);
    logMade(id, makePacks(id, fin, ready), noTemplates);
  },
  remakeLc: (id, a) => {
    if (!a.reason.trim()) throw new ApiError('Give a reason. It is saved in the trade log.', 400);
    const fin = assertCanMake(id);
    const held = listOf(id).filter((p) => p.state === 'onHold');
    if (!held.length) throw new ApiError('There are no LC drafts on hold to remake.', 409);
    const { ready, noTemplates } = candidates(id, fin, (p) => p.state === 'onHold');
    if (!ready.length) throw new ApiError(noTemplates.length ? `No LC draft can be made. ${noTemplateText(noTemplates)}. Ask the admin to load them.` : 'Every bank in the allocation already has a live LC draft.', 409);
    for (const p of held) { p.state = 'cancelled'; quoteFlags.delete(p.id); }
    log(`Cancelled ${plural(held.length, 'LC draft')} on hold, kept for the record: ${a.reason.trim()}`, id);
    logMade(id, makePacks(id, fin, ready), noTemplates, 'Remade');
  },
  editSwift: (id, a) => {
    const p = draftPack(id, a.bank);
    if (a.key === 'expiryDate') return handlers.setDeclaration!(id, { type: 'setDeclaration', bank: a.bank, key: 'expiry', value: a.value || null });
    const f = fieldsOf(id, p).find((x) => x.key === a.key);
    if (!f) throw new ApiError('This field is not on the LC draft.', 400);
    if (f.locked) throw new ApiError(`${R.fieldName(f)} cannot be changed on the draft. To change it, reopen step ${f.key === 'price' ? 2 : 4}.`, 409);
    const v = a.value.trim();
    const old = f.value;
    const had = p.edits[a.key];
    delete p.edits[a.key];
    const source = fieldsOf(id, p).find((x) => x.key === a.key)!.value;
    if (v && v !== source) p.edits[a.key] = v;
    if ((p.edits[a.key] ?? null) === (had ?? null)) return;
    const name = R.fieldName(f);
    log(v && v !== source ? `Changed ${name} on the ${bankShort(p.bank)} LC draft` : `Restored ${name} on the ${bankShort(p.bank)} LC draft to its source value`, id,
      { field: name, from: old || null, to: (v && v !== source ? v : source) || null });
    regen(p);
  },
  setDeclaration: (id, a) => {
    const p = draftPack(id, a.bank);
    const d = p.declarations;
    const label: Record<keyof Declarations, string> = { fema: 'FEMA declaration', ogl: 'OGL status', insuranceValue: 'Insurance value (USD)', policyFileId: 'Insurance policy copy', expiry: '31D Date of expiry' };
    if (!(a.key in label)) throw new ApiError('This item is not a declaration on the LC draft.', 400);
    const shown = (k: keyof Declarations, v: unknown): string | null =>
      k === 'fema' ? (v ? 'Completed' : 'Not completed') : k === 'insuranceValue' ? (v == null ? null : `USD ${Number(v).toLocaleString('en-US')}`) : v == null || v === '' ? null : String(v);
    const before = shown(a.key, d[a.key]);
    switch (a.key) {
      case 'fema': d.fema = !!a.value; break;
      case 'ogl': d.ogl = typeof a.value === 'string' && a.value.trim() ? a.value.trim() : null; break;
      case 'insuranceValue': {
        if (a.value == null || a.value === '') { d.insuranceValue = null; break; }
        const n = Number(a.value);
        if (!Number.isFinite(n) || n <= 0) throw new ApiError('Enter the insurance value in USD as a number above zero.', 400);
        d.insuranceValue = Math.round(n * 100) / 100; break;
      }
      case 'policyFileId': d.policyFileId = typeof a.value === 'string' && a.value ? a.value : null; break;
      case 'expiry': {
        if (a.value == null || a.value === '') { d.expiry = null; break; }
        const s = String(a.value).trim();
        const dmy = /^\d{4}-\d{2}-\d{2}$/.test(s) ? R.isoToDmy(s) : s;
        if (!R.dmyToIso(dmy)) throw new ApiError('Enter the expiry date as a date, for example 30 Oct 2025.', 400);
        d.expiry = dmy; break;
      }
    }
    const after = shown(a.key, d[a.key]);
    if (after === before) return;
    log(`Changed ${label[a.key]} on the ${bankShort(p.bank)} LC draft`, id, { field: label[a.key], from: before, to: after });
    regen(p);
  },
  generatePack: (id, a) => {
    const p = draftPack(id, a.bank);
    const bank = db.banks.find((b) => b.id === p.bank);
    if (!bank?.templates.length) throw new ApiError(`${bankShort(p.bank)} has no document templates in the Bank Master. Ask the admin to load them.`, 409);
    p.docs = R.buildDocs(p.id, bank.templates, ++gen);
    p.generatedAt = nowStamp();
    log(`Generated the ${bank.short} LC documents again from the bank's current templates (${plural(bank.templates.length, 'template')})`, id);
  },
  submitPack: (id, a) => {
    const p = draftPack(id, a.bank);
    const flag = quoteFlag(id, p);
    if (flag) throw new ApiError(flag, 409);
    const missing = R.missingItems(p, fieldsOf(id, p));
    if (missing.length) throw new ApiError(`This draft cannot be submitted. ${R.missingMessage(missing)}`, 409);
    Object.assign(p, { state: 'submitted', submittedBy: me().name, submittedAt: nowStamp(), preparedBy: me().name, decidedBy: undefined, decidedAt: undefined });
    log(`Submitted the ${bankShort(p.bank)} LC draft for approval`, id);
  },
  approvePack: (id, a) => {
    const p = livePack(id, a.bank);
    if (p.state !== 'submitted') throw new ApiError('Only a draft that is submitted for approval can be approved.', 409);
    if (p.preparedBy === me().name) throw new ApiError('You prepared this draft. A different user with LC rights must approve it.', 409);
    Object.assign(p, { state: 'approved', decidedBy: me().name, decidedAt: nowStamp(), returnReason: null });
    log(`Approved the ${bankShort(p.bank)} LC draft for USD ${p.amount.toLocaleString('en-US')}`, id);
  },
  returnPack: (id, a) => {
    const p = livePack(id, a.bank);
    if (p.state !== 'submitted') throw new ApiError('Only a draft that is submitted for approval can be returned.', 409);
    if (p.preparedBy === me().name) throw new ApiError('You prepared this draft. A different user with LC rights must decide on it.', 409);
    if (!a.reason.trim()) throw new ApiError('Give a reason. The preparer sees it on the draft.', 400);
    Object.assign(p, { state: 'draft', decidedBy: me().name, decidedAt: nowStamp(), returnReason: a.reason.trim() });
    log(`Returned the ${bankShort(p.bank)} LC draft for changes: ${a.reason.trim()}`, id);
  },
  emailPack: (id, a) => {
    const p = livePack(id, a.bank);
    if (p.state !== 'approved') throw new ApiError('Only an approved LC draft can be emailed to the bank.', 409);
    const e = a.email;
    if (!/^[^\s@,]+@[^\s@,]+\.[^\s@,]+$/.test(e.to.trim())) throw new ApiError('Enter one valid email address for the bank.', 400);
    if (!e.subject.trim()) throw new ApiError('Enter a subject.', 400);
    const at = nowStamp();
    Object.assign(p, { state: 'sent', sentAt: at, sentBy: me().name });
    const mail: Mail = {
      id: `out-${id}-${p.bank}-${++seq}`, box: 'out', from: db.mailbox.address, name: bankShort(p.bank), subject: e.subject.trim(), type: 'lc', confidence: 100,
      time: at, trade: id, step: 5, state: 'done', unread: false, body: e.body, file: e.attachments[0] ?? null,
      size: e.attachments.length ? `${plural(e.attachments.length, 'attachment')}` : null, linkState: 'confirmed', bank: p.bank,
    };
    db.mails.unshift(mail);
    log(`Emailed the ${bankShort(p.bank)} LC pack to ${e.to.trim()} with ${plural(e.attachments.length, 'attachment')}`, id);
  },
  recordLc: (id, a) => {
    const p = livePack(id, a.bank);
    if (p.state !== 'sent') throw new ApiError('Record the LC number after the pack has been sent to the bank.', 409);
    const no = a.lcNo.trim().toUpperCase();
    if (!/^[A-Z0-9][A-Z0-9/.-]{3,23}$/.test(no)) throw new ApiError('Enter the LC number as the bank wrote it: 4 to 24 letters, digits, slashes or dashes.', 400);
    if (db.lcs.some((l) => l.no?.toUpperCase() === no && l.id !== p.id)) throw new ApiError(`LC number ${no} is already in the LC register.`, 409);
    const raw = a.issuedOn.trim();
    const on = /^\d{4}-\d{2}-\d{2}$/.test(raw) ? R.isoToDmy(raw) : raw;
    const at = Date.parse(R.dmyToIso(on));
    if (!Number.isFinite(at)) throw new ApiError('Enter the issue date as a date.', 400);
    if (at > today()) throw new ApiError('The issue date cannot be later than today.', 400);
    Object.assign(p, { state: 'issued', lcNo: no, issuedOn: on });
    log(`Recorded LC number ${no} for ${bankShort(p.bank)}, issued on ${on}`, id);
    const t = find.trade(id)!;
    const live = listOf(id).filter(R.isLive);
    if (live.length && live.every((x) => x.state === 'issued')) {
      t.status[5] = 'done';
      t.doneNotes[5] = `All ${plural(live.length, 'LC')} issued, ${nowStamp().slice(0, 11)}`;
      log('All LCs of the trade are issued', id);
    }
  },
};

/** Handlers for the step 5 actions. Each keeps the LC register in step after it runs. */
export const h5: Partial<Handlers> = Object.fromEntries(Object.entries(handlers).map(([k, fn]) => [k, (id: string, a: never) => {
  (fn as (i: string, x: never) => void)(id, a);
  syncLcs(id);
}])) as Partial<Handlers>;

// ---- Bank Master templates -----------------------------------------------------------------

function bankOf(id: string): Bank {
  const b = db.banks.find((x) => x.id === id);
  if (!b) throw new ApiError('Bank not found.', 404);
  return b;
}

/** POST /masters/banks/{id}/templates. Adds a Word template, or replaces one and keeps the old file. */
export function uploadBankTemplate(bankId: string, fileName: string, kind: string, name: string, replaces?: string): Bank {
  const b = bankOf(bankId);
  if (!/\.docx$/i.test(fileName)) throw new ApiError('Upload the template as a Word file (.docx).', 400);
  if (!(kind in R.TEMPLATE_KIND)) throw new ApiError('Choose the type of document.', 400);
  const label = name.trim();
  if (!label) throw new ApiError('Enter the name of the document.', 400);
  const fresh: BankTemplate = { id: `${b.id}-u${Date.now().toString(36)}${++seq}`, name: label, kind: kind as TemplateKind, fileName, updatedAt: nowStamp() };
  if (replaces) {
    const i = b.templates.findIndex((t) => t.id === replaces);
    if (i < 0) throw new ApiError('That template is no longer in the bank\'s set. Reload the page.', 404);
    const old = b.templates[i];
    (templateHistory[b.id] ??= []).push(old);
    b.templates[i] = fresh;
    log(`Replaced the ${b.short} template "${old.name}" with ${fileName}. The earlier file is kept.`, 'Admin');
    return b;
  }
  if (b.templates.length >= R.MAX_TEMPLATES) throw new ApiError(`A bank can have up to ${R.MAX_TEMPLATES} document templates. Replace or remove one first.`, 409);
  if (b.templates.some((t) => t.name.toLowerCase() === label.toLowerCase())) throw new ApiError(`${b.short} already has a template named "${label}". Replace that one instead.`, 409);
  b.templates.push(fresh);
  log(`Added the ${b.short} template "${label}" (${R.TEMPLATE_KIND[fresh.kind]}) from ${fileName}`, 'Admin');
  return b;
}

/** DELETE /masters/banks/{id}/templates/{tid}. The file is kept; drafts already made keep their documents. */
export function removeBankTemplate(bankId: string, template: string): Bank {
  const b = bankOf(bankId);
  const t = b.templates.find((x) => x.id === template);
  if (!t) throw new ApiError('That template is no longer in the bank\'s set. Reload the page.', 404);
  (templateHistory[b.id] ??= []).push(t);
  b.templates = b.templates.filter((x) => x.id !== template);
  log(`Removed the ${b.short} template "${t.name}". Drafts already made keep their documents.`, 'Admin');
  return b;
}
