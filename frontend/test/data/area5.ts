// Purpose: test store and commands for step 5: one LC application for each LC line that is linked to a trade.
// It holds the typed fields and declarations, the bank's documents, the check by a second person (a company
// setting), the day the signed papers went to the bank (D36) and the LC number. Also the bank template
// uploads of the Bank Master and the LC register rows.
// Rules: a command that breaks a rule throws ApiError with a sentence the user can act on; every change
// writes one audit line, field edits with the old and the new value.
// Called by state.ts, actions.ts, adapter.ts, area4.ts and mis.ts through the exports below.
import { ApiError } from '@/api/contract';
import * as R from '@/api/rules/lc';
import type { Bank, BankTemplate, Declarations, Mail, Pack, TemplateKind } from '@/api/types';
import { approvedVessel, contractTerms } from './area123';
import { linesOf, rawLine, totals, valueOf } from './area4';
import type { RawLine } from './seedPlan';
import { packAudit, packs as seedPacks, type SeedPack } from './seedPacks';
import { db, find, log, me, nowStamp, type Handlers } from './state';

// ---- Store -------------------------------------------------------------------------------

/** The application of each LC line, by line id. Quantity, amount and bank always come from the line. */
const store: Record<string, SeedPack> = structuredClone(seedPacks);
/** Earlier versions of replaced or removed bank templates, kept, never overwritten (Q-S5-A05-1). */
const templateHistory: Record<string, BankTemplate[]> = {};
let gen = 1;
let seq = 0;

// The audit lines go in time order among the others, and the register shows the rows at once.
queueMicrotask(() => {
  for (const e of packAudit) {
    const i = db.audit.findIndex((x) => Date.parse(x.t) < Date.parse(e.t));
    db.audit.splice(i < 0 ? db.audit.length : i, 0, { ...e });
  }
  db.trades.forEach((t) => syncLcs(t.id));
});

const blank = (): SeedPack => ({ state: 'draft', edits: {}, declarations: { fema: false, femaValues: {}, ogl: null, insuranceValue: null, policyFileId: null, expiry: null }, docs: [], generatedAt: null });
const dataOf = (line: string): SeedPack => (store[line] ??= blank());
/** Today as a UTC date, the same way ISO dates such as "2025-09-09" are read. */
const today = () => Date.parse(R.dmyToIso(nowStamp().slice(0, 11)));
const bankShort = (id: string | null) => db.banks.find((b) => b.id === id)?.short ?? 'the bank';
const plural = (n: number, w: string) => `${n} ${w}${n === 1 ? '' : 's'}`;
const refuse = (ok: unknown, message: string, status = 409) => { if (!ok) throw new ApiError(message, status); };
const applies = (l: RawLine) => l.payment.kind !== 'cad' && !!l.bank;

// ---- Read model --------------------------------------------------------------------------

/** Why the bank's documents cannot be made yet. */
function blocksOf(id: string, l: RawLine): string[] {
  const t = find.trade(id)!, out: string[] = [];
  if (t.status[2] !== 'done') out.push('Step 2, sales contract, is not approved.');
  if (t.status[3] !== 'done') out.push('Step 3, vessel and compliance, is not approved.');
  const sum = totals(id); if (sum.text) out.push(sum.text);
  if (l.rate != null && t.price != null && l.rate !== t.price) out.push(`The rate of ${l.name} is ${R.money(l.rate)} and the contract price is ${R.money(t.price)}. Correct one of them.`);
  if (!l.quote?.goAhead) out.push('Finance has not given the go-ahead yet.');
  const cur = R.otherCurrency(contractTerms(id).price); if (cur) out.push(`The contract is priced in ${cur}. LCs are opened in USD only.`);
  if (!R.hasDocuments(find.supplier(t.supplier))) out.push('The supplier has no documents required (46A) in the Supplier Master. Ask the admin to add them.');
  if (!db.banks.find((b) => b.id === l.bank)?.templates.length) out.push(`${bankShort(l.bank)} has no document templates in the Bank Master. Ask the admin to add them.`);
  return out;
}

function view(id: string, l: RawLine): Pack {
  const d = dataOf(l.id), t = find.trade(id)!, bank = find.bank(l.bank!), amount = valueOf(l) ?? 0;
  const p: Pack = {
    id: `lc-${l.id}`, line: l.id, bank: l.bank, vessel: approvedVessel(id)?.name ?? l.vessel, needsCheck: db.company.packCheck, swift: [], blocks: [], problems: [], qty: l.qty ?? 0, amount, amountWords: R.amountInWords(amount),
    fundingCode: l.quote?.goAhead ? l.quote.fundingCode : null, tenorDays: l.payment.kind === 'sight' ? 0 : l.payment.days, ...d, givenOn: l.givenOn,
  };
  const all = { terms: contractTerms(id), contractNo: t.contractNo ?? null, pack: p, bank, supplier: find.supplier(t.supplier), banks: db.banks, vessel: approvedVessel(id) };
  // The funding code is for users who may view financing only.
  p.swift = R.swiftFields(all).filter((f) => f.key !== 'fundingCode');
  if (me().access.financing === 'none') p.fundingCode = null;
  if (!p.docs.length) p.docs = R.buildDocs(p.id, bank.templates, 0).map((x) => ({ ...x, state: x.state === 'byHand' ? x.state : 'missing', wordFileId: null, pdfFileId: null }));
  else p.docs = R.docStates(p, p.swift);
  if (p.state === 'draft' || p.state === 'documents') {
    p.blocks = blocksOf(id, l);
    p.problems = [...(p.state === 'draft' ? ['Generate the LC documents first.'] : []), ...R.missingItems(p, p.swift).map((x) => `${x} is missing.`)];
  }
  return p;
}

/** Keeps the trade's rows in the LC register in step with its LC applications. */
export function syncLcs(id: string) {
  const t = find.trade(id);
  if (!t) return;
  const rows = packsOf(id).map((p) => ({ ...R.lcRow({ id, tc: t.tc, supplier: t.supplier, commodity: find.commodity(t.commodity)?.code ?? t.commodity, vessel: p.vessel }, p), name: rawLine(p.line)?.name ?? null }));
  db.lcs = [...db.lcs.filter((l) => l.trade !== id || !l.line), ...rows];
}

// ---- Exports used by other areas ---------------------------------------------------------

/** The LC applications of a trade, in the order of its LC lines. */
export const packsOf = (id: string): Pack[] => linesOf(id).filter(applies).map((l) => view(id, l));
/** The step 5 part of a trade's detail; empty for a user without the LC view right. */
export const detail5 = (id: string): { packs: Pack[] } => ({ packs: me().access.lc === 'none' ? [] : packsOf(id) });
export const issuedNo = (line: string): string | null => (store[line]?.state === 'issued' ? store[line].lcNo ?? null : null);
/** The line moved to another trade: its application starts again. True when work was lost. */
export function lineMoved(line: string, from: string | null): boolean {
  const had = !!store[line] && !!from;
  delete store[line];
  return had;
}
/** A value of the line changed: the documents must be made again. True when there were documents or typed values. */
export function lineTermsChanged(line: string, reason: string): boolean {
  const d = store[line];
  if (!d) return false;
  const had = !!d.generatedAt || d.state !== 'draft' || Object.keys(d.edits).length > 0;
  if (d.state === 'submitted' || d.state === 'approved') d.returnReason = reason;
  Object.assign(d, { state: 'draft', generatedAt: null, docs: [] });
  return had;
}
/** A reopened step 1, 2 or 3 sends the applications that are not with the bank back to draft. */
export function backToDraft(id: string, reason: string) {
  const back = linesOf(id).filter((l) => !l.givenOn && lineTermsChanged(l.id, reason));
  if (back.length) log(`The LC documents of ${back.map((l) => l.name).join(', ')} must be made again: ${reason}`, id, undefined, 'System');
  syncLcs(id);
}
/** Whether the signed-in user has something to do on the trade's LCs (for "Needs your action"). */
export const lcNeedsMe = (id: string): boolean => packsOf(id).some((p) => p.state !== 'issued' && (p.state !== 'submitted' || p.submittedBy !== me().name));

// ---- Commands ------------------------------------------------------------------------------

function open(id: string, a: { line: string }): { p: Pack; d: SeedPack; l: RawLine } {
  const l = linesOf(id).find((x) => x.id === a.line);
  refuse(l && applies(l), 'There is no LC application for this line.', 404);
  return { p: view(id, l!), d: dataOf(l!.id), l: l! };
}
function draft(id: string, a: { line: string }) {
  const x = open(id, a);
  refuse(x.p.state !== 'submitted', 'This application waits for approval. It can be changed only after the approver returns it.');
  refuse(x.p.state === 'draft' || x.p.state === 'documents', `This LC is ${R.PACK_STATUS[x.p.state].toLowerCase()} and can no longer be changed.`);
  return x;
}
/** A changed value makes the documents out of date. */
const changed = (d: SeedPack) => { if (d.generatedAt) Object.assign(d, { state: 'draft', generatedAt: null, docs: [] }); };

const DECL: Record<keyof Declarations, string> = { fema: 'FEMA declaration', femaValues: 'FEMA form values', ogl: 'OGL status', insuranceValue: 'Insurance value (USD)', policyFileId: 'Insurance policy copy', expiry: '31D Date of expiry' };
function shown(k: keyof Declarations, v: unknown): string | null {
  if (k === 'femaValues') return JSON.stringify(v);
  if (k === 'fema') return v ? 'Completed' : 'Not completed';
  if (v == null || v === '') return null;
  return k === 'insuranceValue' ? `USD ${Number(v).toLocaleString('en-US')}` : String(v);
}
function declared(d: Declarations, key: keyof Declarations, value: unknown) {
  const text = typeof value === 'string' ? value.trim() : '';
  if (key === 'fema') d.fema = !!value;
  else if (key === 'ogl') d.ogl = text || null;
  else if (key === 'policyFileId') d.policyFileId = text || null;
  else if (key === 'femaValues') for (const [k, v] of Object.entries((value ?? {}) as Record<string, string | null>)) { if (v == null) delete d.femaValues[k]; else d.femaValues[k] = v; }
  else if (key === 'insuranceValue') {
    const n = Number(value); const none = value == null || value === '';
    refuse(none || n > 0, 'Enter the insurance value in USD as a number above zero.', 400);
    d.insuranceValue = none ? null : Math.round(n * 100) / 100;
  } else {
    const dmy = /^\d{4}-\d{2}-\d{2}$/.test(text) ? R.isoToDmy(text) : text;
    refuse(!dmy || R.dmyToIso(dmy), 'Enter the expiry date as a date, for example 30 Oct 2025.', 400);
    d.expiry = dmy || null;
  }
}

const handlers: Partial<Handlers> = {
  editSwift: (id, a) => {
    if (a.key === 'expiryDate') return handlers.setDeclaration!(id, { type: 'setDeclaration', line: a.line, key: 'expiry', value: a.value || null });
    const { p, d, l } = draft(id, a);
    const f = p.swift.find((x) => x.key === a.key);
    refuse(f, 'This field is not on the LC application.', 400);
    refuse(!f!.locked, `${R.fieldName(f!)} cannot be changed here. It comes from the LC line or the contract.`);
    const v = a.value.trim(), had = d.edits[a.key];
    delete d.edits[a.key];
    const source = view(id, l).swift.find((x) => x.key === a.key)!.value;
    if (v && v !== source) d.edits[a.key] = v;
    if ((d.edits[a.key] ?? null) === (had ?? null)) return;
    log(`${d.edits[a.key] ? 'Changed' : 'Restored'} ${R.fieldName(f!)} on ${l.name}`, id, { field: R.fieldName(f!), from: f!.value || null, to: (d.edits[a.key] ?? source) || null });
    changed(d);
  },
  setDeclaration: (id, a) => {
    const { d, l } = draft(id, a);
    const before = shown(a.key, d.declarations[a.key]);
    declared(d.declarations, a.key, a.value);
    const after = shown(a.key, d.declarations[a.key]);
    if (after === before) return;
    log(`Changed ${DECL[a.key]} on ${l.name}`, id, { field: DECL[a.key], from: before, to: after });
    changed(d);
  },
  generatePack: (id, a) => {
    const { p, d, l } = draft(id, a);
    refuse(!p.blocks.length, p.blocks.join(' '));
    Object.assign(d, { state: 'documents', docs: R.buildDocs(p.id, find.bank(l.bank!).templates, ++gen), generatedAt: nowStamp(), preparedBy: me().name });
    log(`Generated the LC documents of ${l.name} from the templates of ${find.bank(l.bank!).name}`, id);
  },
  submitPack: (id, a) => {
    const { p, d, l } = draft(id, a);
    const wrong = [...p.blocks, ...p.problems];
    refuse(!wrong.length, wrong.join(' '));
    Object.assign(d, { state: 'submitted', submittedBy: me().name, submittedAt: nowStamp(), preparedBy: me().name, decidedBy: null, decidedAt: null });
    log(`Submitted the LC documents of ${l.name} for approval`, id);
  },
  approvePack: (id, a) => {
    const { p, d, l } = open(id, a);
    refuse(p.state === 'submitted', 'Only LC documents that wait for approval can be approved.');
    refuse(p.submittedBy !== me().name, 'You prepared these documents. A different user must approve them.');
    Object.assign(d, { state: 'approved', decidedBy: me().name, decidedAt: nowStamp(), returnReason: null });
    log(`Approved the LC documents of ${l.name}`, id);
  },
  returnPack: (id, a) => {
    const { p, d, l } = open(id, a);
    refuse(p.state === 'submitted' || p.state === 'approved', 'Only LC documents that are submitted or approved can be returned.');
    refuse(a.reason.trim(), 'Give a reason. The preparer sees it on the application.', 400);
    Object.assign(d, { state: 'draft', generatedAt: null, docs: [], decidedBy: me().name, decidedAt: nowStamp(), returnReason: a.reason.trim() });
    log(`Returned the LC documents of ${l.name} for changes: ${a.reason.trim()}`, id);
  },
  giveToBank: (id, a) => {
    const { p, d, l } = open(id, a);
    refuse(p.state !== 'given' && p.state !== 'issued', 'The bank already has this LC.');
    if (p.needsCheck) refuse(p.state === 'approved', 'A second person must approve the LC documents first.');
    else refuse(!p.blocks.length && !p.problems.length, [...p.blocks, ...p.problems].join(' '));
    const at = Date.parse(a.date), last = l.quote?.validUntil;
    refuse(Number.isFinite(at), 'Enter the day as a date.', 400);
    refuse(at <= today(), 'The day cannot be in the future.', 400);
    refuse(!l.date || a.date >= l.date, `The LC date of ${l.name} is ${R.isoToDmy(l.date ?? '')}. It cannot go out earlier.`, 400);
    refuse(!last || a.date <= last, `The funding quote ended on ${R.isoToDmy(last ?? '')}.`, 400);
    l.givenOn = a.date;
    Object.assign(d, { state: 'given', givenBy: me().name });
    log(`Gave the LC application of ${l.name} to ${find.bank(l.bank!).name} on ${R.isoToDmy(a.date)}`, id);
  },
  emailPack: (id, a) => {
    const { p, d, l } = open(id, a), e = a.email;
    refuse(p.state === 'approved' || p.state === 'given' || p.state === 'issued' || (!p.needsCheck && p.state === 'documents'), 'Only finished LC documents can be emailed to the bank.');
    refuse(/^[^\s@,]+@[^\s@,]+\.[^\s@,]+$/.test(e.to.trim()), 'Enter one valid email address for the bank.', 400);
    refuse(e.subject.trim(), 'Enter a subject.', 400);
    Object.assign(d, { sentAt: nowStamp(), sentBy: me().name });
    const mail: Mail = {
      id: `out-${id}-${l.id}-${++seq}`, box: 'out', from: db.mailbox.address, name: bankShort(l.bank), subject: e.subject.trim(), type: 'lc', confidence: 100, time: nowStamp(), trade: id, step: 5, state: 'done', unread: false,
      body: e.body, file: e.attachments[0] ?? null, size: e.attachments.length ? plural(e.attachments.length, 'attachment') : null, linkState: 'confirmed', bank: l.bank, files: [],
    };
    db.mails.unshift(mail);
    log(`Emailed a copy of the LC documents of ${l.name} to ${e.to.trim()}`, id);
  },
  recordLc: (id, a) => {
    const { p, d, l } = open(id, a);
    refuse(p.state === 'given', 'Record the LC number after the application was given to the bank.');
    const no = a.lcNo.trim().toUpperCase();
    refuse(/^[A-Z0-9][A-Z0-9/.-]{3,23}$/.test(no), 'Enter the LC number as the bank wrote it: 4 to 24 letters, digits, slashes or dashes.', 400);
    refuse(!db.lcs.some((x) => x.no?.toUpperCase() === no && x.id !== p.id), `LC number ${no} is already in the LC register.`);
    const on = /^\d{4}-\d{2}-\d{2}$/.test(a.issuedOn.trim()) ? R.isoToDmy(a.issuedOn.trim()) : a.issuedOn.trim();
    const at = Date.parse(R.dmyToIso(on));
    refuse(Number.isFinite(at), 'Enter the issue date as a date.', 400);
    refuse(at <= today(), 'The issue date cannot be later than today.', 400);
    Object.assign(d, { state: 'issued', lcNo: no, issuedOn: on });
    log(`Recorded LC number ${no} for ${l.name}, issued on ${on}`, id);
    const t = find.trade(id)!, all = packsOf(id);
    if (t.current === 5 && all.every((x) => x.state === 'issued')) {
      t.status[5] = 'done';
      t.doneNotes[5] = `All ${plural(all.length, 'LC')} issued, ${nowStamp().slice(0, 11)}`;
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
