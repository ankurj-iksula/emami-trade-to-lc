// Purpose: the LC draft rules shared by the Step 5 screen and the test data: the MT 700 field
// list of one draft (each value with its source), the document list from the issuing bank's own
// template set, what is still missing before submit, the amount in words and the LC register row.
// Pure functions, no side effects. The backend owns the real rules; these follow the same defaults:
// - values come from the confirmed contract, master data, the approved allocation or the bank
//   template, and a required field with no source shows "To fill" (S5-W04, Q-S5-A05-2);
// - 46A and 47A come from the supplier's two clause lists; 48, 71B and 78 from the bank's own text;
// - quantity, price, LC amount, currency, issuing bank, funding code and confirmation cost are
//   locked on the draft (Q-S5-A08-1);
// - the expiry date is entered by the user, the contract's expiry rule is shown beside it (Q-S5-F12-1);
// - the draft is not checked against the contract (Q11); an edit of a contract value is only marked.
import type { ContractKey } from '../domain';
import type { Bank, BankTemplate, Lc, LcStatus, Pack, PackDoc, PackState, SourceTag, Supplier, SwiftField, TcField, TemplateKind } from '../types';

export type Terms = Partial<Record<ContractKey, string | null>>;
export interface VesselRef { name: string; imo: string | null }

/** The applicant (field 50) as held in the company master. */
export const APPLICANT = 'Emami Agrotech Ltd, 687 Anandapur, E M Bypass, Kolkata 700107, India';

export const SOURCE_LABEL: Record<SourceTag, string> = {
  sc: 'Confirmed contract', mst: 'Master data', fin: 'Approved allocation', calc: 'Calculated', tpl: 'Bank template', user: 'Entered on the draft',
};

/** The Q13 status of a draft, plus on hold and cancelled, which are not LC statuses. */
export const PACK_STATUS: Record<PackState, string> = {
  draft: 'Draft', submitted: 'Submitted for approval', approved: 'Approved', sent: 'Sent to bank', issued: 'Issued', onHold: 'On hold', cancelled: 'Cancelled',
};
export const LC_FLOW: PackState[] = ['draft', 'submitted', 'approved', 'sent', 'issued'];
/** A draft that still counts: not cancelled. */
export const isLive = (p: Pack) => p.state !== 'cancelled';

export const TEMPLATE_KIND: Record<TemplateKind, string> = {
  form: 'Bank LC application form', annexure: 'Annexure I (SWIFT format LC draft)', fema: 'FEMA declaration', ogl: 'OGL declaration',
  insurance: 'Insurance declaration', undertaking: 'LC undertaking', covering: 'Covering letter', stamp: 'Stamp paper text', other: 'Other document',
};
/** Most templates a bank can hold (P-M04). */
export const MAX_TEMPLATES = 12;

/** The policy copy the user attaches to every pack (Q-S5-D08-1). */
export const POLICY_DOC = 'Marine insurance policy copy';
/** Listed in every pack; filled only when the bank has a stamp paper template (Q-S5-D07-1). */
export const STAMP_DOC = 'Stamp paper';

// ---- Numbers and dates ---------------------------------------------------------------------

const ONES = ['', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine', 'Ten', 'Eleven', 'Twelve', 'Thirteen', 'Fourteen', 'Fifteen', 'Sixteen', 'Seventeen', 'Eighteen', 'Nineteen'];
const TENS = ['', '', 'Twenty', 'Thirty', 'Forty', 'Fifty', 'Sixty', 'Seventy', 'Eighty', 'Ninety'];
function under1000(n: number): string {
  const h = Math.floor(n / 100), r = n % 100;
  const rest = r < 20 ? ONES[r] : `${TENS[Math.floor(r / 10)]}${r % 10 ? ' ' + ONES[r % 10] : ''}`;
  return [h ? `${ONES[h]} Hundred` : '', rest].filter(Boolean).join(' ');
}
function words(n: number): string {
  if (n === 0) return 'Zero';
  const parts: string[] = [];
  for (const [size, name] of [[1e9, 'Billion'], [1e6, 'Million'], [1e3, 'Thousand'], [1, '']] as const) {
    const chunk = Math.floor(n / size) % 1000;
    if (chunk) parts.push(`${under1000(chunk)}${name ? ' ' + name : ''}`);
  }
  return parts.join(' ');
}
/** The LC amount in words, from the same figure as 32B (S5-F09, S5-W15). */
export function amountInWords(amount: number): string {
  const total = Math.round(amount * 100);
  const cents = total % 100, dollars = Math.floor(total / 100);
  return `US Dollars ${words(dollars)}${cents ? ` and Cents ${words(cents)}` : ''} Only`;
}
export const money = (n: number) => n.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

/** The first number in a contract price text such as "USD 1,168.00 per MT CNF Kandla"; null when there is none. */
export function priceFromText(s: string | null | undefined): number | null {
  const m = /(\d[\d,]*(?:\.\d+)?)/.exec(s ?? '');
  const n = m ? Number(m[1].replace(/,/g, '')) : NaN;
  return Number.isFinite(n) && n > 0 ? n : null;
}
const CURRENCIES = ['EUR', 'GBP', 'INR', 'JPY', 'CNY', 'AED', 'SGD', 'CHF', 'MYR', 'IDR', 'BRL', 'ARS'];
/** A currency other than USD named in the contract price, or null (Q-S5-F10-1). */
export function otherCurrency(price: string | null | undefined): string | null {
  return CURRENCIES.find((c) => new RegExp(`\\b${c}\\b`).test(price ?? '')) ?? null;
}

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
/** "2025-10-30" to "30 Oct 2025". */
export function isoToDmy(iso: string): string {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso);
  return m ? `${m[3]} ${MONTHS[Number(m[2]) - 1]} ${m[1]}` : iso;
}
/** "30 Oct 2025" to "2025-10-30"; empty when the text is not such a date. */
export function dmyToIso(dmy: string | null | undefined): string {
  const m = /^(\d{1,2}) ([A-Za-z]{3}) (\d{4})$/.exec((dmy ?? '').trim());
  const mo = m ? MONTHS.indexOf(m[2][0].toUpperCase() + m[2].slice(1, 3).toLowerCase()) : -1;
  return m && mo >= 0 ? `${m[3]}-${String(mo + 1).padStart(2, '0')}-${m[1].padStart(2, '0')}` : '';
}

// ---- Inputs from the trade detail --------------------------------------------------------

/** The confirmed contract terms from the contract terms card; a value not in the contract is null. */
export function termsFromFields(fields: TcField[]): Terms {
  return Object.fromEntries(fields.map((f) => [f.key, f.found === false || !f.value?.trim() ? null : f.value.trim()])) as Terms;
}

/** Splits an old single clause list into documents required (46A) and additional conditions (47A).
 *  Used only for a supplier whose two lists are both empty: a line that starts with "46A" goes into
 *  46A, every other line goes into 47A. */
export function splitClauses(clauses: string[]): { docs: string[]; conditions: string[] } {
  const docs: string[] = [], conditions: string[] = [];
  for (const raw of clauses) {
    const c = raw.trim();
    if (!c) continue;
    const d = /^46A\s*[:.-]?\s*(.*)$/i.exec(c);
    const a = /^47A\s*[:.-]?\s*(.*)$/i.exec(c);
    if (d) { if (d[1]) docs.push(d[1]); } else conditions.push(a ? a[1] : c);
  }
  return { docs, conditions: conditions.filter(Boolean) };
}

const clean = (lines: string[] | null | undefined) => (lines ?? []).map((x) => x.trim()).filter(Boolean);

/** The supplier's 46A documents required and 47A additional conditions, from the Supplier Master.
 *  The two separate lists win; the old joined clause list is read only when both are empty. */
export function supplierClauses(s: Pick<Supplier, 'clauses' | 'documents' | 'conditions'>): { docs: string[]; conditions: string[] } {
  const docs = clean(s.documents), conditions = clean(s.conditions);
  if (docs.length || conditions.length) return { docs, conditions };
  return splitClauses(clean(s.clauses));
}
/** Whether the supplier has any standard clause. LC drafts cannot be made without one (Q-S5-F22-1). */
export function hasClauses(s: Pick<Supplier, 'clauses' | 'documents' | 'conditions'> | null | undefined): boolean {
  if (!s) return false;
  const c = supplierClauses(s);
  return c.docs.length + c.conditions.length > 0;
}

const numbered = (lines: string[]) => lines.map((l, i) => `${i + 1}. ${l}`).join('\n');

// ---- MT 700 fields -------------------------------------------------------------------------

export interface SwiftCtx {
  terms: Terms;
  /** The contract number on the trade, used when the terms card has none (manual upload, S5-F01). */
  contractNo: string | null;
  pack: Pack; bank: Bank; supplier: Supplier; banks: Bank[];
  vessel: VesselRef | null;
}

/** Builds the field list of one LC draft. The user's edits (pack.edits) replace the source values. */
export function swiftFields({ terms, contractNo, pack, bank, supplier, banks, vessel }: SwiftCtx): SwiftField[] {
  const T = (k: ContractKey) => terms[k]?.trim() || '';
  const price = pack.qty ? pack.amount / pack.qty : 0;
  const clauses = supplierClauses(supplier);
  const nominated = T('advisingBank');
  const nominatedBank = nominated ? banks.find((b) => nominated.toLowerCase().includes(b.name.toLowerCase()) || (!!b.swift && nominated.toUpperCase().includes(b.swift))) : undefined;
  // Fields 48, 71B and 78 are the issuing bank's own wording, kept in the Bank Master.
  const bankText = (k: keyof Bank['bankText']) => bank.bankText?.[k]?.trim() ?? '';
  const noText = `${bank.short} has no text for this field in the Bank Master. Ask the admin to add it (Admin, Banks and templates), or type it here.`;
  const goods = T('commodity')
    ? `${pack.qty.toLocaleString('en-US')} MT ${T('commodity')}${T('quality') ? `, ${T('quality')}` : ''}, at USD ${money(price)} per MT${T('parity') ? ` ${T('parity')}` : ''}${T('origin') ? `. Origin: ${T('origin')}` : ''}.`
    : '';
  const F = (key: string, tag: string, label: string, value: string, source: SourceTag, o: { locked?: boolean; required?: boolean; hint?: string } = {}): SwiftField =>
    ({ key, tag, label, value, source, ...o });
  const req = { required: true };
  const lock = { locked: true, required: true };

  const defs: SwiftField[] = [
    F('contractNo', '', 'Contract number', T('contractNo') || contractNo || '', 'sc', req),
    F('formOfLc', '40A', 'Form of documentary credit', T('lcForm'), 'sc', req),
    F('expiryDate', '31D', 'Date of expiry', pack.declarations.expiry ?? '', 'user', req),
    F('expiryPlace', '31D', 'Place of expiry', T('expiryPlace'), 'sc', req),
    F('applicant', '50', 'Applicant', APPLICANT, 'mst', req),
    F('beneficiaryName', '59', 'Beneficiary name', T('beneficiaryName'), 'sc', req),
    F('beneficiaryAddress', '59', 'Beneficiary address', T('beneficiaryAddress'), 'sc', req),
    F('quantity', '', 'Quantity of this tranche', `${pack.qty.toLocaleString('en-US')} MT`, 'fin', lock),
    F('price', '', 'Price per MT', `USD ${money(price)}`, 'sc', lock),
    F('amount', '32B', 'Currency code and amount', `USD ${money(pack.amount)}`, 'calc', lock),
    F('amountWords', '32B', 'Amount in words', pack.amountWords, 'calc', lock),
    F('tolerance', '39A', 'Percentage credit amount tolerance', T('tolerance'), 'sc', req),
    F('availableWith', '41A', 'Available with, by', nominated ? `${nominated}, by negotiation` : '', 'sc', req),
    F('nominatedSwift', '41A', 'SWIFT code of the nominated bank', nominatedBank?.swift ?? '', 'mst', req),
    F('draftsAt', '42C', 'Drafts at', pack.tenorDays != null ? `${pack.tenorDays} days` : '', 'fin', req),
    F('drawee', '42A', 'Drawee (issuing bank)', `${bank.name}${bank.swift ? ` (${bank.swift})` : ''}`, 'fin', lock),
    F('partialShipment', '43P', 'Partial shipments', T('partialShipment'), 'sc', req),
    F('transhipment', '43T', 'Transhipment', T('transhipment'), 'sc', req),
    F('loadPort', '44E', 'Port of loading', T('loadPort'), 'sc', req),
    F('dischargePort', '44F', 'Port of discharge', T('dischargePort'), 'sc', req),
    F('latestShipment', '44C', 'Latest date of shipment', T('latestShipment'), 'sc', req),
    F('parity', '', 'Shipment terms (parity)', T('parity'), 'sc', req),
    F('extensionClause', '', 'Shipment period extension', T('extensionClause'), 'sc', req),
    F('goods', '45A', 'Description of goods', goods, 'sc', req),
    F('vessel', '', 'Vessel name and IMO number', vessel ? `${vessel.name}${vessel.imo ? `, IMO ${vessel.imo}` : ''}` : '', 'mst'),
    F('documentsRequired', '46A', 'Documents required', numbered(clauses.docs), 'mst', req),
    F('additionalConditions', '47A', 'Additional conditions', numbered(clauses.conditions), 'mst', req),
    F('presentation', '48', 'Period for presentation', bankText('presentation'), 'mst', { required: true, ...(bankText('presentation') ? {} : { hint: noText }) }),
    F('confirmation', '49', 'Confirmation instructions', '', 'user', req),
    F('reimbursingBank', '53D', 'Reimbursing bank', '', 'user'),
    F('adviseThrough', '57D', 'Advise through bank', nominated, 'sc'),
    F('charges', '71B', 'Charges', bankText('charges'), 'mst', { required: true, ...(bankText('charges') ? {} : { hint: noText }) }),
    F('senderInfo', '72', 'Sender to receiver information', '', 'user'),
    F('instructions', '78', 'Instructions to the paying, accepting or negotiating bank', bankText('instructions'), 'mst', { required: true, ...(bankText('instructions') ? {} : { hint: noText }) }),
    F('fundingCode', '', 'Funding code', pack.fundingCode ?? '', 'fin', lock),
    F('confirmationCost', '', 'Confirmation cost', pack.confPct != null ? `${pack.confPct.toFixed(2)}% per year` : '', 'fin', lock),
  ];

  return defs.map((d) => {
    const e = pack.edits[d.key];
    if (d.locked || d.key === 'expiryDate' || e == null) return d;
    const differs = d.source === 'sc' && !!d.value && e.trim() !== d.value;
    const { hint: _unused, ...rest } = d; // the "no text in the master" hint no longer applies once typed
    void _unused;
    return { ...rest, value: e, edited: true, ...(differs ? { contractValue: d.value } : {}) };
  });
}

/** A required field with no value: shows "To fill" and blocks submit. */
export const toFill = (f: SwiftField) => !!f.required && !f.value.trim();
export const fieldName = (f: SwiftField) => (f.tag ? `${f.tag} ${f.label}` : f.label);

// ---- Documents -----------------------------------------------------------------------------

const slug = (s: string) => s.replace(/[^A-Za-z0-9]+/g, '_').replace(/^_|_$/g, '');

/** The pack's documents: one per template of the issuing bank (S5-D09), the policy copy the user
 *  attaches (Q-S5-D08-1) and the stamp paper item when the bank has no stamp paper template (Q-S5-D07-1).
 *  gen numbers the generated files, so a new generation gives new file ids. */
export function buildDocs(packId: string, templates: BankTemplate[], gen: number): PackDoc[] {
  const docs: PackDoc[] = templates.map((t) => ({
    templateId: t.id, name: t.name, kind: t.kind, state: 'ready',
    wordFileId: `${packId}-${slug(t.id)}-g${gen}.docx`, pdfFileId: `${packId}-${slug(t.id)}-g${gen}.pdf`,
  }));
  docs.push({ templateId: null, name: POLICY_DOC, kind: 'other', state: 'missing', wordFileId: null, pdfFileId: null });
  if (!templates.some((t) => t.kind === 'stamp')) docs.push({ templateId: null, name: STAMP_DOC, kind: 'stamp', state: 'byHand', wordFileId: null, pdfFileId: null });
  return docs;
}

/** Sets each document's state from the draft's values, and the covering letter's enclosures. */
export function docStates(pack: Pack, fields: SwiftField[]): PackDoc[] {
  const d = pack.declarations;
  const fieldsMissing = fields.some(toFill);
  const covering = pack.docs.find((x) => x.kind === 'covering' && x.templateId);
  return pack.docs.map((doc) => {
    let state: PackDoc['state'] = doc.state;
    if (doc.templateId == null) {
      if (doc.name === POLICY_DOC) state = d.policyFileId ? 'ready' : 'missing';
    } else if (doc.kind === 'fema') state = d.fema ? 'ready' : 'missing';
    else if (doc.kind === 'ogl') state = d.ogl?.trim() ? 'ready' : 'missing';
    else if (doc.kind === 'insurance') state = d.insuranceValue != null && d.insuranceValue > 0 ? 'ready' : 'missing';
    else if (doc.kind === 'form' || doc.kind === 'annexure') state = fieldsMissing ? 'missing' : 'ready';
    else state = 'ready';
    const out: PackDoc = { ...doc, state };
    if (doc.templateId == null && doc.name === POLICY_DOC) out.pdfFileId = d.policyFileId;
    if (covering && doc === covering) out.enclosures = pack.docs.filter((x) => x !== covering).map((x) => x.name);
    return out;
  });
}

/** Why a document is or is not ready, in words the user can act on. */
export function docNote(doc: PackDoc, bankShort: string, made = true): string {
  if (doc.state === 'byHand') return `${bankShort} has no stamp paper template. Arrange the stamp paper by hand.`;
  if (doc.state === 'ready') return doc.templateId ? `Filled from the ${bankShort} template.` : 'Attached by the user.';
  if (doc.templateId == null) return 'Attach the current policy copy under Declarations.';
  if (!made) return 'Not generated yet.';
  const why: Partial<Record<TemplateKind, string>> = {
    fema: 'Complete the FEMA declaration under Declarations.', ogl: 'Set the OGL status under Declarations.', insurance: 'Enter the insurance value under Declarations.',
    form: 'Some LC fields are still to fill.', annexure: 'Some LC fields are still to fill.',
  };
  return why[doc.kind] ?? 'Not complete yet.';
}

// ---- Submit check --------------------------------------------------------------------------

/** Everything still missing before the draft can be submitted for approval (S5-A09, Q-S5-D08-1). */
export function missingItems(pack: Pack, fields: SwiftField[]): string[] {
  const d = pack.declarations;
  const out: string[] = [];
  if (!d.fema) out.push('FEMA declaration');
  if (!d.ogl?.trim()) out.push('OGL status');
  if (d.insuranceValue == null || !(d.insuranceValue > 0)) out.push('Insurance value');
  if (!d.policyFileId) out.push('Insurance policy copy');
  for (const f of fields) if (toFill(f)) out.push(`Field ${fieldName(f)}`);
  return out;
}
export const missingMessage = (items: string[]) => items.map((x) => `${x} is missing.`).join(' ');

// ---- LC register ---------------------------------------------------------------------------

const LC_STATUS: Partial<Record<PackState, LcStatus>> = { draft: 'Draft', onHold: 'Draft', submitted: 'Submitted for approval', approved: 'Approved', sent: 'Sent to bank', issued: 'Issued' };

/** The LC register row of a draft; null for a cancelled draft. */
export function lcRow(trade: { id: string; supplier: string; commodity: string; vessel: string | null }, p: Pack): Lc | null {
  const status = LC_STATUS[p.state];
  if (!status) return null;
  return {
    id: p.id, no: p.state === 'issued' ? p.lcNo ?? null : null, issued: p.state === 'issued' ? p.issuedOn ?? null : null,
    bank: p.bank, supplier: trade.supplier, commodity: trade.commodity, qty: p.qty, amount: p.amount, tenorDays: p.tenorDays, status,
    trade: trade.id, vessel: trade.vessel, fundingCode: p.fundingCode, confPct: p.confPct,
  };
}
