// Purpose: test data of the LC plan: its versions, the LC lines with their funding quotes, the changes of the
// newest version and a file whose columns are not known yet. Together the lines show every state:
//   T-208: four LCs with the go-ahead, one of them with the bank (locked).
//   T-216: a quote that does not fit its line, a quote that ends before the LC date, and a line without a quote.
//   T-223: linked before its vessel is approved. T-214: the total is short, and a free line may belong to it.
//   T-441: a CAD line, which needs no LC. The other lines are free, one with a bank and a supplier that are
//   not in the masters.
import type { AuditEntry, BankAsk, PartKey, Payment, PlanChange, PlanColumns, PlanVersion, QuotePart, RateTerms } from '@/api/types';

export interface RawQuote {
  parts: Partial<Record<PartKey, QuotePart>>; validUntil: string | null; fundingCode: string | null; source: 'email' | 'hand' | 'banks';
  mailId: string | null; newerMailId: string | null; receivedAt: string; by: string | null; goAhead: { by: string; at: string; byEmail?: boolean } | null; costStatement: { fileId: string; name: string } | null;
  check?: ('validUntil' | 'match')[]; doubts?: string[];
}
export interface RawLine {
  id: string; name: string; trade: string | null; vessel: string | null; bank: string | null; bankText: string | null; supplier: string | null; supplierText: string | null;
  commodity: string | null; commodityText: string | null; date: string | null; qty: number | null; rate: number | null; payment: Pick<Payment, 'kind' | 'days'>; currency: string;
  givenOn: string | null; changedBy: string | null; fromVersion: number; quote: RawQuote | null; asked: string | null; history: { t: string; who: string; what: string }[];
}

const part = (bank: string, rate: string, confidence: number | null = 96, checked = false, terms: RateTerms | null = null): QuotePart => ({ bank, rate, confidence, checked, terms });
/** What an interim funding rate is made of. */
const interim = (margin: number, days: number): RateTerms => ({ base: '1M SOFR', margin, minimum: 'USD 350', days });
const quote = (p: Partial<RawQuote>): RawQuote => ({ parts: {}, validUntil: null, fundingCode: null, source: 'email', mailId: null, newerMailId: null, receivedAt: '2025-08-25T17:40', by: null, goAhead: null, costStatement: null, ...p });
const given = { by: 'Treasury User', at: '2025-08-26T09:15' };
/** The final quote email of finance is the go-ahead. */
const byEmail = { by: 'Finance User', at: '2025-08-25T17:40', byEmail: true };
const line = (n: number, bank: string | null, supplier: string | null, commodity: string | null, qty: number | null, rate: number | null, date: string | null, p: Partial<RawLine>): RawLine => ({
  id: String(100 + n), name: `LC-${String(n).padStart(2, '0')}`, trade: null, vessel: null, bank, bankText: null, supplier, supplierText: null, commodity, commodityText: null, date, qty, rate,
  payment: { kind: 'usance', days: 180 }, currency: 'USD', givenOn: null, changedBy: null, fromVersion: 3, quote: null, asked: null,
  history: [{ t: '2025-08-25T10:05', who: 'System', what: 'Read from version 3 of the LC plan' }], ...p,
});

export const lines: RawLine[] = [
  line(1, 'hdfc', 'northfield', 'cdsbo', 1500, 1168, '2025-08-25', { trade: 'T-208', vessel: 'MT Aurora', givenOn: '2025-08-26', asked: '2025-08-25T18:30',
    quote: quote({ parts: { conf: part('DBS Bank Singapore', '0.40% per year'), interim: part('HDFC Bank', 'SOFR + 0.90%', 96, false, interim(0.9, 14)), ra: part('HDFC Bank', '6.85% per year') }, validUntil: '2025-09-09', fundingCode: 'FC-HDFC-0831', goAhead: byEmail }),
    history: [{ t: '2025-08-26T10:30', who: 'Trade User', what: 'The LC application was given to HDFC Bank on 26 Aug 2025' }, { t: '2025-08-26T09:15', who: 'Treasury User', what: 'Finance gave the go-ahead' }, { t: '2025-08-25T18:10', who: 'Trade User', what: 'Linked to T-208' }, { t: '2025-08-25T10:05', who: 'System', what: 'Read from version 3 of the LC plan' }] }),
  line(2, 'ubi', 'northfield', 'cdsbo', 1500, 1168, '2025-08-26', { trade: 'T-208', vessel: 'MT Aurora', asked: '2025-08-25T18:30',
    quote: quote({ parts: { conf: part('Zurcher Kantonalbank', '0.45% per year'), ra: part('Union Bank of India', '6.90% per year') }, validUntil: '2025-09-09', fundingCode: 'FC-UBI-2508', goAhead: byEmail, costStatement: { fileId: 'att-61', name: 'UBI_cost_statement.pdf' } }) }),
  line(3, 'ib', 'northfield', 'cdsbo', 1000, 1168, '2025-08-28', { trade: 'T-208', vessel: 'MT Aurora', asked: '2025-08-25T18:30',
    quote: quote({ parts: { conf: part('DBS Bank Singapore', '0.50% per year') }, goAhead: byEmail }) }),
  line(4, 'cbi', 'northfield', 'cdsbo', 1000, 1168, '2025-09-01', { trade: 'T-208', vessel: 'MT Aurora', asked: '2025-08-25T18:30', changedBy: 'Trade User',
    quote: quote({ source: 'hand', by: 'Treasury Team', receivedAt: '2025-08-26T08:50', newerMailId: 'eml-27', parts: { conf: part('Zurcher Kantonalbank', '0.48% per year', null, true), interim: part('Central Bank of India', 'SOFR + 1.05%', null, true) }, validUntil: '2025-09-07', goAhead: given }) }),
  line(5, 'citi', 'carrow', 'cdsbo', 2000, 1176, '2025-09-02', { trade: 'T-216', vessel: 'MT Blue Pioneer', asked: '2025-08-22T10:05',
    quote: quote({ mailId: 'eml-26', parts: { conf: part('Citi London', '0.32% per year', 95), interim: part('Citi India', 'SOFR + 0.95%', 71, false, interim(0.95, 14)), ra: part('Citi India', '6.95% per year', 93) }, validUntil: '2025-09-12', fundingCode: 'CITI-TF-8812', check: ['match'], doubts: ['The email says 1,900 MT, and LC-05 has 2,000 MT.'] }) }),
  line(6, 'axis', 'carrow', 'cdsbo', 1200, 1176, '2025-09-10', { trade: 'T-216', vessel: 'MT Blue Pioneer', asked: '2025-08-22T10:05', changedBy: 'Trade User',
    quote: quote({ mailId: 'eml-26', parts: { conf: part('Axis Bank, Singapore', '0.45% per year') }, validUntil: '2025-09-04', doubts: ['The quote ends on 04 Sep 2025, before the LC date.'] }) }),
  line(7, 'hdfc', 'carrow', 'cdsbo', 1000, 1176, '2025-09-10', { trade: 'T-216', vessel: 'MT Blue Pioneer', asked: '2025-08-25T18:30' }),
  line(8, 'icici', 'verdania', 'cdsbo', 4000, 1170, '2025-09-20', { trade: 'T-223', vessel: 'MT Star Polaris', asked: '2025-08-25T18:30' }),
  line(9, 'hdfc', 'averna', 'rbdpl', 1500, 1020, '2025-09-25', { trade: 'T-214', payment: { kind: 'usance', days: 120 } }),
  line(10, 'axis', 'averna', 'rbdpl', 2000, 1020, '2025-09-25', { payment: { kind: 'usance', days: 120 } }),
  line(11, null, 'bayline', 'cpo', 6000, 985, '2025-09-05', { trade: 'T-441', bank: 'ubi', payment: { kind: 'cad', days: null } }),
  line(12, 'axis', 'meranti', 'cpo', 5000, 990, '2025-09-15', { payment: { kind: 'sight', days: null } }),
  line(13, 'rbl', 'greenseed', 'sfo', 3000, 1120, '2025-09-18', { payment: { kind: 'usance', days: 90 } }),
  line(14, null, null, 'cdsbo', 2500, 1172, '2025-10-05', { bankText: 'Coastal Bank, Singapore', supplierText: 'Pampa Oils Trading' }),
  line(15, 'ubi', 'verdania', 'cdsbo', null, null, '2025-10-10', { commodity: null, commodityText: 'SBO' }),
];

export const versions: PlanVersion[] = [
  { id: 'v5', no: 5, file: 'LC plan draft.xlsx', sender: 'Trade User', receivedAt: '2025-08-26T10:28', lines: 0, mailId: null, status: 'notUsed', canUse: true, reason: 'The sender is not in the finance team.' },
  { id: 'v4', no: 4, file: 'Funding calendar Sep 2025.xlsx', sender: 'Finance User', receivedAt: '2025-08-26T10:20', lines: 0, mailId: 'eml-28', status: 'needsColumns', reason: null },
  { id: 'v3', no: 3, file: 'LC plan 25 Aug 2025.xls', sender: 'Finance User', receivedAt: '2025-08-25T10:05', lines: 15, mailId: 'eml-25', status: 'inUse', reason: '2 rows below the table were not read, because they are loose notes.' },
  { id: 'v2', no: 2, file: 'LC plan 18 Aug 2025.xlsx', sender: 'Finance User', receivedAt: '2025-08-18T09:40', lines: 14, mailId: null, status: 'replaced', reason: null },
  { id: 'v1', no: 1, file: 'LC plan 11 Aug 2025.xlsx', sender: 'Treasury Team', receivedAt: '2025-08-11T16:15', lines: 12, mailId: null, status: 'replaced', reason: null },
];

const c = (id: string, l: string, label: string, what: string, from: string | null, to: string | null, p: Partial<PlanChange>): PlanChange =>
  ({ id, line: l, lineName: `LC-${String(Number(l) - 100).padStart(2, '0')}`, label, what, from, to, confidence: null, question: null, ask: null, yes: null, no: null, result: null, why: null, ...p });
export const changes: PlanChange[] = [
  c('c1', '106', 'Axis Bank, Carrow', 'Quantity', '1,200 MT', '1,500 MT', { key: 'qty', question: 'conflict', ask: 'A person set this value. Use the value of the plan?', yes: 'Use the plan\'s value', no: 'Keep ours' }),
  c('c2', '112', 'Axis Bank, Meranti', 'LC bank', null, 'Axiss Bk', { key: 'bank', confidence: 71, question: 'lowConfidence', ask: 'Is this value read correctly?', yes: 'Yes, use it', no: 'No, keep the line as it is' }),
  c('c3', '115', 'Union Bank of India, Verdania', 'LC line', null, null, { question: 'missing', ask: 'This line is not in the new plan. Remove it?', yes: 'Remove the line', no: 'Keep the line' }),
  c('c4', '108', 'ICICI Bank, Verdania', 'LC date', '15 Sep 2025', '20 Sep 2025', { key: 'date', result: 'Updated' }),
  c('c5', '109', 'HDFC Bank, Averna', 'Rate', '1,015.00', '1,020.00', { key: 'rate', result: 'Updated' }),
  c('c6', '101', 'HDFC Bank, Northfield', 'LC date', '25 Aug 2025', '29 Aug 2025', { key: 'date', result: 'Not updated', why: 'The LC application was given to the bank on 26 Aug 2025, so the line is locked.' }),
  c('c7', '114', 'Coastal Bank, Singapore', 'LC line', null, 'LC-14', { result: 'Added' }),
];

const fields: PlanColumns['fields'] = [
  { key: 'bank', label: 'LC bank', needed: true }, { key: 'supplier', label: 'Supplier', needed: true }, { key: 'qty', label: 'Quantity', needed: true }, { key: 'rate', label: 'Rate per MT', needed: true },
  { key: 'date', label: 'LC date', needed: true }, { key: 'vessel', label: 'Vessel', needed: false }, { key: 'commodity', label: 'Commodity', needed: false }, { key: 'payment', label: 'Payment type', needed: false }, { key: 'currency', label: 'Currency', needed: false },
];
/** Like the server: a name that stands in several columns of a row gets the group name of the row above in front. */
const titlesOf = (rows: string[][]) => rows.map((r, n) => r.map((cell, i) => {
  if (!cell || r.filter((x) => x === cell).length < 2 || !n) return cell;
  const group = (rows[n - 1] ?? []).slice(0, i + 1).filter(Boolean).at(-1);
  return group ? `${group} / ${cell}` : cell;
}));
const sheet = (name: string, rows: string[][]) => ({ name, rows, titles: titlesOf(rows) });
const BODY = [
  ['HDFC Bank', 'Northfield Commodities', 'MT Aurora', 'CDSBO', '1500', '1168', '25-08-2025', '180 days', 'DBS Bank Singapore', '0.40%'],
  ['Union Bank of India', 'Northfield Commodities', 'MT Aurora', 'CDSBO', '1500', '1168', '26-08-2025', '180 days', '', ''],
  ['Axis Bank', 'Carrow International', 'MT Blue Pioneer', 'CDSBO', '1200', '1176', '10-09-2025', '180 days', '', ''],
  ['ICICI Bank', 'Verdania BV', 'MT Star Polaris', 'CDSBO', '4000', '1170', '20-09-2025', '180 days', '', ''],
];
const GROUP_ROW = ['', '', '', 'Cargo', '', '', 'Letter of Credit', '', 'Confirmation', ''];
const picked = { bank: 'Opening bank', supplier: 'Seller', qty: 'MT', rate: 'Cargo / Rate', date: 'Open on', vessel: 'Ship', commodity: 'Oil', payment: 'Tenor' };
/** The file of version 4: a title row and two rows of names, and two columns called Rate. */
export const columns: PlanColumns = {
  version: 'v4', file: 'Funding calendar Sep 2025.xlsx', fields,
  sheets: [
    sheet('September', [['Funding calendar, September 2025', '', '', '', '', '', '', '', '', ''], GROUP_ROW, ['Opening bank', 'Seller', 'Ship', 'Oil', 'MT', 'Rate', 'Open on', 'Tenor', 'Bank', 'Rate'], ...BODY]),
    sheet('Notes', [['Prepared by', 'Finance'], ['Last change', '26-08-2025']]),
  ],
  saved: null, suggested: { sheet: 'September', headerRow: 3, columns: picked }, missing: [],
};
/** The columns of the version in use, to correct a wrong choice. */
export const columnsInUse: PlanColumns = {
  version: 'v3', file: 'LC plan 25 Aug 2025.xls', fields,
  sheets: [sheet('LC details', [GROUP_ROW, ['Opening bank', 'Seller', 'Ship', 'Oil', 'MT', 'Rate', 'Open on', 'Tenor', 'Bank', 'Rate'], ...BODY])],
  saved: { sheet: 'LC details', headerRow: 2, columns: picked }, suggested: null, missing: [],
};

/** Bank questions of T-216: two replies to compare and one email that did not go out. */
export const asks: BankAsk[] = [
  { id: 'ask-1', line: '107', bank: 'zkb', parts: ['conf'], state: 'replied', sentAt: '2025-08-25T11:10', failure: null, reply: { conf: '0.42% per year', interim: null, ra: null, validUntil: '2025-09-15', mailId: null, at: '2025-08-25T16:20' } },
  { id: 'ask-2', line: '107', bank: 'hdfc', parts: ['conf', 'ra'], state: 'replied', sentAt: '2025-08-25T11:12', failure: null, reply: { conf: '0.47% per year', interim: null, ra: '6.80% per year', validUntil: '2025-09-12', mailId: null, at: '2025-08-26T09:05' } },
  { id: 'ask-3', line: '107', bank: 'dbs', parts: ['interim'], state: 'failed', sentAt: null, failure: 'The mail server did not accept the address.', reply: null },
];

export const planAudit: AuditEntry[] = [
  { t: '26 Aug 2025 09:15', who: 'Treasury User', what: 'Finance gave the go-ahead for LC-01, LC-02, LC-03 and LC-04', ref: 'T-208' },
  { t: '25 Aug 2025 18:30', who: 'System', what: 'Asked finance for the quote of LC-01, LC-02, LC-03, LC-04', ref: 'T-208' },
  { t: '25 Aug 2025 18:10', who: 'Trade User', what: 'Linked LC-01, LC-02, LC-03 and LC-04 of the LC plan', ref: 'T-208' },
  { t: '25 Aug 2025 10:05', who: 'System', what: 'Read version 3 of the LC plan with 15 lines', ref: 'LC plan' },
  { t: '25 Aug 2025 12:10', who: 'Trade User', what: 'Changed the quantity of LC-06', ref: 'T-216', field: 'LC-06 quantity', from: '1,000 MT', to: '1,200 MT' },
];
