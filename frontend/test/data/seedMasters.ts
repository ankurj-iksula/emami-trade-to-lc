// Purpose: demo master data for the mock adapter (suppliers, banks, commodities, ports,
// vessels, rules, users, roles, templates, audit). Live mode reads these from the API instead.
import type { AuditEntry, Bank, BankTemplate, Commodity, Company, Lists, MailboxSettings, Port, Report, RoleMatrix, Rule, Supplier, Template, User, Vessel } from '@/api/types';

/** The demo user signed in at start. The user menu can switch to any demo user (mock only). */
export const meId = 'u1';
/** Admin lists start empty; empty means check by hand (Q8, Q-S5-F18-1). */
export const lists: Lists = { classSocieties: [], oglStatuses: [], referenceRates: ['LIBOR', 'SOFR', 'Term-SOFR'] };
export const company: Company = { applicant: 'Emami Agrotech Ltd\nKolkata, India', rfqCc: 'treasury@emamiagrotech.example', mailDomain: 'emamiagrotech.example', financeEmail: 'finance@emamiagrotech.example', askBanks: true, packCheck: true };
export const mailbox: MailboxSettings = { address: 'trade.automation@emamiagrotech.example', lastSync: '10:32', connected: true, emailsThisWeek: 7, thresholds: { high: 90, medium: 80 } };

const s = (id: string, name: string, short: string, country: string, banks: string[], lcType: string, trades: number, clauses: string[], status: Supplier['status'] = 'Active'): Supplier =>
  ({ id, name, short, country, banks, lcType, trades, status, clauses, ...splitDemo(clauses) });
/** Demo split of the clause list: certificates and bills of lading are documents (46A); the rest are conditions (47A). */
function splitDemo(clauses: string[]) {
  const isDoc = (c: string) => /B\/L|certificate|surveyor/i.test(c);
  return { documents: clauses.filter(isDoc), conditions: clauses.filter((c) => !isDoc(c)) };
}
export const suppliers: Supplier[] = [
  s('northfield', 'Northfield Commodities SA', 'Northfield', 'Switzerland', ['ubi', 'ib', 'cbi'], 'Usance 180 days BL', 12, ['FOSFA 51 cl.2 and FOSFA 54 quality clause', 'Tank cleanliness clause (epoxy or stainless steel)', 'Surveyor: Cotecna or Intertek', 'B/L to order of the issuing bank', 'Beneficiary certificate (Northfield Geneva format)']),
  s('averna', 'Averna Commodities SA', 'Averna', 'Switzerland', ['hdfc', 'axis'], 'Usance 120 days BL', 8, ['PORAM quality clause', 'Surveyor: SGS', 'B/L to order of the issuing bank', 'Beneficiary certificate']),
  s('verdania', 'Verdania BV', 'Verdania', 'Netherlands', ['icici', 'ubi'], 'Usance 180 days BL', 6, ['FOSFA 51 quality clause', 'Tank cleanliness clause', 'Surveyor: Intertek', 'B/L to order of the issuing bank', 'Beneficiary certificate', 'Weight final at load port']),
  s('meranti', 'Meranti Oils Sdn Bhd', 'Meranti', 'Malaysia', ['axis', 'hdfc', 'indusind'], 'UPAS 90 days', 5, ['PORAM quality clause', 'Surveyor: SGS', 'B/L to order of the issuing bank', 'Beneficiary certificate']),
  s('golden', 'Golden Acre International', 'Golden Acre', 'Singapore', ['dbs', 'hdfc'], 'Sight', 4, ['PORAM quality clause', 'Surveyor: SGS', 'B/L to order of the issuing bank']),
  s('carrow', 'Carrow International SA', 'Carrow', 'Switzerland', ['citi', 'hdfc'], 'Usance 180 days BL', 4, ['FOSFA 51 quality clause', 'Tank cleanliness clause', 'Surveyor: Cotecna', 'B/L to order of the issuing bank', 'Beneficiary certificate']),
  s('greenseed', 'Green Seed Trading DMCC', 'Green Seed', 'UAE', ['rbl', 'idfc'], 'Usance 90 days BL', 3, ['FOSFA quality clause', 'Surveyor: Intertek', 'B/L to order of the issuing bank']),
  s('bayline', 'Bayline Singapore Pte Ltd', 'Bayline', 'Singapore', ['ubi', 'axis'], 'Sight', 2, ['PORAM quality clause', 'Surveyor: SGS', 'B/L to order of the issuing bank', 'Beneficiary certificate']),
  s('corvina', 'Corvina International', 'Corvina', 'Switzerland', ['hsbc', 'icici'], 'Usance 120 days BL', 2, ['FOSFA 51 quality clause', 'Surveyor: Intertek'], 'Draft'),
  s('ibexa', 'Ibexa Singapore', 'Ibexa', 'Singapore', ['sbi', 'hdfc'], 'Sight', 1, [], 'Draft'),
];

/** A demo document set for a bank: the form, Annexure I, declarations and letters (10 to 12 templates, P-M04). */
const DOC_SET: [string, BankTemplate['kind']][] = [
  ['LC application form', 'form'], ['Annexure I (SWIFT format)', 'annexure'], ['FEMA declaration cum undertaking', 'fema'],
  ['OGL declaration', 'ogl'], ['Marine insurance declaration', 'insurance'], ['LC undertaking (interest for late payment)', 'undertaking'],
  ['Covering letter', 'covering'], ['Stamp paper text', 'stamp'], ['Beneficiary details sheet', 'other'], ['Import declaration (goods)', 'other'],
];
const docSet = (bank: string, n: number, short: string): BankTemplate[] =>
  DOC_SET.slice(0, n).map(([name, kind], i) => ({ id: `${bank}-t${i + 1}`, name, kind, fileName: `${short}_${name.replace(/[^A-Za-z0-9]+/g, '_')}.docx`, updatedAt: '11 Aug 2025' }));
/** n: how many templates the bank has loaded (0 means none yet). rfq: whether its RFQ template is set. */
const b = (id: string, name: string, short: string, swift: string, branch: string, email: string, n: number, rfq: boolean, _limit: number | null, _used: number, role: Bank['role'] = 'Issuing'): Bank =>
  ({ id, name, short, swift, branch, email, role, rfqTemplateId: rfq ? 'rfq' : null, templates: docSet(id, n, short), bankText: n ? BANK_TEXT : NO_TEXT });
/** Demo wording for MT 700 fields 48, 71B and 78, set for the banks whose templates are loaded. */
const BANK_TEXT = {
  presentation: 'Documents must be presented within 21 days after the date of shipment, but within the validity of the credit.',
  charges: 'All bank charges outside India are for the account of the beneficiary.',
  instructions: 'On receipt of documents that comply with the credit, we will pay as instructed by the presenting bank.',
};
const NO_TEXT = { presentation: '', charges: '', instructions: '' };
export const banks: Bank[] = [
  b('ubi', 'Union Bank of India', 'UBI', 'TESTIN14', 'Industrial Finance Branch, Kolkata', 'trade@unionbankofindia.example', 10, true, 600, 0),
  b('ib', 'Indian Bank', 'IB', 'TESTIN10', 'India Exchange Place, Kolkata', 'trade@indianbank.example', 10, true, 90, 0),
  b('cbi', 'Central Bank of India', 'CBI', 'TESTIN03', 'N.S. Road, Kolkata', 'trade@centralbank.example', 10, true, 250, 0),
  b('axis', 'Axis Bank', 'Axis', 'TESTIN01', 'Park Street, Kolkata', 'trade.fin@axisbank.example', 10, true, 400, 0),
  b('hdfc', 'HDFC Bank', 'HDFC', 'TESTIN06', 'Camac Street, Kolkata', 'trade@hdfcbank.example', 10, true, 600, 0),
  b('icici', 'ICICI Bank', 'ICICI', 'TESTIN08', 'JBS Haldane, Kolkata', 'tradeops@icicibank.example', 10, true, 550, 0),
  b('citi', 'Citi India', 'Citi', 'TESTIN04', 'Camac Street, Kolkata', 'tradesvc.in@citi.example', 0, true, 400, 0),
  b('bob', 'Bank of Baroda', 'BOB', 'TESTIN02', 'Kolkata', 'trade@bankofbaroda.example', 10, true, 200, 0),
  b('idfc', 'IDFC First Bank', 'IDFC', 'TESTIN09', 'Kolkata', 'tradefin@idfcfirstbank.example', 0, true, 150, 0),
  b('indusind', 'IndusInd Bank', 'IndusInd', 'TESTIN11', 'Park Mansions, Kolkata', 'trade.fin@indusind.example', 0, false, null, 0),
  b('dbs', 'DBS Bank India', 'DBS', 'TESTIN05', 'Park Avenue, Kolkata', 'trade.in@dbs.example', 0, true, 200, 0),
  b('rbl', 'RBL Bank', 'RBL', 'TESTIN12', 'Park Street, Kolkata', 'trade.finance@rblbank.example', 0, true, 80, 0),
  b('hsbc', 'HSBC India', 'HSBC', 'TESTIN07', 'Stephen Court, Kolkata', 'tradein@hsbc.example', 0, true, 300, 0),
  b('sbi', 'State Bank of India, London', 'SBI London', 'TESTGB13', '15 King Street, London', 'trade1.sbiuk@statebank.example', 0, false, 0, 0, 'Reimbursing'),
  b('zkb', 'Zurcher Kantonalbank', 'ZKB', 'TESTCH15', 'Zurich', 'trade@zkb.example', 0, false, 0, 0, 'Confirming'),
];

export const commodities: Commodity[] = [
  { id: 'cdsbo', code: 'CDSBO', hs: '15071000', name: 'Crude Degummed Soybean Oil (edible grade)', origins: 'Argentina, Brazil', spec: 'FOSFA 51 cl.2 / 54' },
  { id: 'cpo', code: 'CPO', hs: '15111000', name: 'Crude Palm Oil', origins: 'Indonesia, Malaysia, Thailand', spec: 'PORAM' },
  { id: 'rbdpl', code: 'RBDPL', hs: '15119010', name: 'Refined Bleached Deodorised Palm Olein', origins: 'Indonesia, Malaysia', spec: 'PORAM / FOSFA' },
  { id: 'sfo', code: 'SFO', hs: '15121110', name: 'Crude Sunflower Oil', origins: 'Ukraine, Russia, Argentina', spec: 'FOSFA' },
];

export const ports: Port[] = [
  { id: 'kandla', name: 'Kandla (Deendayal)', code: 'INIXY', country: 'India', type: 'Discharge', draft: 10.7, isps: true },
  { id: 'haldia', name: 'Haldia', code: 'INHAL', country: 'India', type: 'Discharge', draft: 9.0, isps: true },
  { id: 'krishnapatnam', name: 'Krishnapatnam', code: 'INKRI', country: 'India', type: 'Discharge', draft: 17.0, isps: true },
  { id: 'sanlorenzo', name: 'San Lorenzo', code: 'ARSLO', country: 'Argentina', type: 'Load', draft: 10.5, isps: true },
  { id: 'paranagua', name: 'Paranagua', code: 'BRPNG', country: 'Brazil', type: 'Load', draft: 13.0, isps: true },
  { id: 'rosario', name: 'Rosario', code: 'ARROS', country: 'Argentina', type: 'Load', draft: 10.0, isps: true },
  { id: 'dumai', name: 'Dumai', code: 'IDDUM', country: 'Indonesia', type: 'Load', draft: 12.5, isps: true },
];

const v = (imo: string, name: string, flag: string, built: number, dwt: number, tankCbm: number, draft: number, cls: string, pi: string, coating: string, last3: string[], owner: string, priorNames: string, drydock: string, sire: string, tradesWithEmami: number, pump: string, loa: string): Vessel =>
  ({ imo, name, flag, built, dwt, tankCbm, draft, cls, inClass: true, pi, piIG: true, coating, isps: true, sanctions: 'Clear', last3, cleanLast3: true, owner, priorNames, drydock, piCover: 'USD 1 bn', sire, tradesWithEmami, pump, loa, heating: 'Yes', extra: [] });
export const vessels: Vessel[] = [
  v('9100009', 'MT Aurora', 'Croatia', 2004, 47201, 48650, 12.6, 'Bureau Veritas', 'Gard', 'Epoxy', ['Soy oil', 'Palm oil', 'Sunflower oil'], 'Aurora Tankers Ltd', 'Ex Aurora Star (2018)', 'Mar 2024', '22 Feb 2025', 3, '3,500 MT per hour', '183.0 / 32.2 m'),
  v('9412366', 'MT Star Polaris', 'Comoros', 2010, 49990, 54100, 10.2, 'Lloyds Register', 'Skuld', 'Stainless steel', ['Palm oil', 'Palm olein', 'Soy oil'], 'Polaris Tankers Ltd', 'None', 'Aug 2023', '14 Jan 2025', 5, '3,000 MT per hour', '183.2 / 32.2 m'),
  v('9512384', 'MT Elbe Hamburg', 'Liberia', 2011, 50200, 53800, 11.0, 'ABS', 'UK P&I', 'Epoxy', ['Palm oil', 'Soy oil', 'Palm oil'], 'Elbe Ship Management', 'None', 'Nov 2023', '09 Mar 2025', 2, '3,200 MT per hour', '183.0 / 32.2 m'),
  v('9612503', 'MT Blue Pioneer', 'Norway', 2013, 43000, 47600, 10.5, 'DNV', 'Gard', 'Stainless steel', ['Soy oil', 'Sunflower oil', 'Palm oil'], 'Pioneer Tankers AS', 'None', 'Apr 2024', '02 Apr 2025', 4, '2,800 MT per hour', '182.8 / 32.2 m'),
  v('9719627', 'MT Istria Tiger', 'Romania', 2016, 52300, 56200, 11.8, 'RINA', 'American Club', 'Epoxy', ['Palm oil', 'Palm oil', 'Soy oil'], 'Istria Shipmanagement', 'None', 'Jun 2024', '18 Apr 2025', 1, '3,300 MT per hour', '183.0 / 32.2 m'),
];

export const rules: Rule[] = [
  { id: 'imo', name: 'IMO number', on: true, crit: 'The IMO number in the nomination email matches the Q88.' },
  { id: 'capacity', name: 'Capacity', on: true, crit: 'Cargo capacity, in the same unit as the contract quantity, covers the quantity plus tolerance. When the Q88 gives cubic metres only, check by hand.' },
  { id: 'insurance', name: 'Insurance', on: true, crit: 'P and I cover and hull and machinery cover are valid on the vessel ETA, or today when there is no ETA.' },
  { id: 'class', name: 'Class', on: true, crit: 'The class society is on the approved list. While the list is empty, check by hand.' },
  { id: 'age', name: 'Vessel age', on: false, limit: null, crit: 'Vessel is at most {limit} years old.' },
]

export const users: User[] = [
  { id: 'u1', name: 'Trade User', email: 'trade.user@emamiagrotech.example', role: 'Trade', title: 'AVP Trade', last: '26 Aug 2025, 09:32', active: true },
  { id: 'u2', name: 'Treasury User', email: 'treasury.user@emamiagrotech.example', role: 'Treasury', title: 'Treasury Manager', last: '26 Aug 2025, 08:15', active: true },
  { id: 'u3', name: 'Trade Approver', email: 'trade.approver@emamiagrotech.example', role: 'Import and export', title: 'AVP Import/Export', last: '25 Aug 2025, 18:44', active: true },
  { id: 'u4', name: 'Treasury Team', email: 'treasury@emamiagrotech.example', role: 'Treasury', title: 'Treasury', last: '26 Aug 2025, 10:01', active: true },
  { id: 'u6', name: 'Finance User', email: 'finance.user@emamiagrotech.example', role: 'Finance', title: 'VP Finance', last: '26 Aug 2025, 09:05', active: true },
  { id: 'u5', name: 'Audit', email: 'audit@emamiagrotech.example', role: 'Audit (read only)', title: 'Internal audit', last: '24 Aug 2025, 14:22', active: true },
];

export const roleMatrix: RoleMatrix = {
  roles: ['Trade', 'Import and export', 'Treasury', 'Finance', 'Audit (read only)', 'Administrator'],
  areas: [
    { area: 'Mailbox and document review', key: 'mailbox', access: ['edit', 'edit', 'view', 'view', 'view', 'edit'] },
    { area: 'Step 1 and 2: trade confirmation and contract', key: 'trade', access: ['edit', 'view', 'view', 'view', 'view', 'edit'] },
    { area: 'Step 3: vessel and compliance', key: 'vessel', access: ['edit', 'edit', 'view', 'view', 'view', 'edit'] },
    { area: 'Step 4: LC plan and LC lines', key: 'lc_plan', access: ['edit', 'view', 'edit', 'edit', 'view', 'edit'] },
    { area: 'Step 4: funding quotes and rates', key: 'financing', access: ['none', 'none', 'edit', 'edit', 'view', 'edit'] },
    { area: 'Step 4: finance go-ahead', key: 'go_ahead', access: ['none', 'none', 'edit', 'edit', 'none', 'edit'] },
    { area: 'Step 5: LC applications and LC numbers', key: 'lc', access: ['edit', 'edit', 'view', 'view', 'view', 'edit'] },
    { area: 'MIS reports and Excel export', key: 'mis', access: ['edit', 'edit', 'edit', 'edit', 'view', 'edit'] },
    { area: 'Admin: masters, templates and rules', key: 'admin', access: ['none', 'none', 'none', 'edit', 'view', 'edit'] },
  ],
}

export const templates: Template[] = [
  { id: 'quote_request', name: 'Quote request to finance', used: 'Step 4, sent to finance by the system', subject: 'Quote request: {contract}, {supplier}',
    body: 'Dear finance team,\n\nPlease get a funding quote for the LC lines below.\n\n{lines}\n\nPlease reply to this email with the bank and the rate of each part, and until when the quote is valid.\n\nRegards,\nTrade to LC' },
  { id: 'rfq', name: 'Quote request to bank', used: 'Step 4, sent to each bank that finance asks', subject: 'Quote request: {contract}, {supplier}',
    body: 'Dear {bank} team,\n\nPlease send us your quote for {parts} of the LC below.\n\n{lines}\n\nPlease reply to this email with the rate, the funding code and until when the quote is valid.\n\nRegards,\nTreasury, Emami Agrotech Ltd' },
  { id: 'pack', name: 'LC documents to bank', used: 'Step 5, the optional email copy of the LC documents', subject: 'LC application: {trade} - {supplier} - USD {amount}',
    body: 'Dear Sir or Madam,\n\nPlease find attached our application for an irrevocable documentary LC for USD {amount} in favour of {supplier}, with the supporting declarations.\n\nKindly debit our current account {account} for your charges.\n\nRegards,\n{user}\nEmami Agrotech Ltd' },
];

export const audit: AuditEntry[] = [
  { t: '26 Aug 2025 10:32', who: 'System', what: 'Mailbox sync: 7 new emails classified', ref: 'Mailbox' },
  { t: '26 Aug 2025 09:15', who: 'Treasury User', what: 'Gave the go-ahead for LC-01, LC-02, LC-03 and LC-04', ref: 'T-208' },
  { t: '26 Aug 2025 08:50', who: 'Treasury Team', what: 'Saved the funding quote of LC-04', ref: 'T-208' },
  { t: '25 Aug 2025 18:02', who: 'Trade Approver', what: 'Approved vessel MT Aurora; class accepted by hand: Bureau Veritas, IACS member', ref: 'T-208' },
  { t: '25 Aug 2025 16:40', who: 'Trade User', what: 'Accepted origin variance: contract origin wider than TC', ref: 'T-208' },
  { t: '25 Aug 2025 11:20', who: 'Treasury User', what: 'Changed confidence thresholds to 90 and 80', ref: 'Admin' },
  { t: '24 Aug 2025 14:22', who: 'Audit', what: 'Exported R9 Audit trail to Excel', ref: 'MIS' },
];

export const reports: Report[] = [
  ['R1', 'Trade confirmations register', 'Every TC received, with how it was read, fields not found and fields edited, by supplier.'],
  ['R2', 'Sales contract reconciliation', 'Every difference between TC and contract, with the decision and its reason.'],
  ['R3', 'Vessel compliance log', 'Every nomination with the Q88 values and the four check results.'],
  ['R4', 'Financing quotes', 'Every funding quote, by LC line, with the bank and rate of each part and the go-ahead.'],
  ['R5', 'LC register', 'Every LC by bank, with amount, tenor and status.'],
  ['R6', 'Supplier Performance Report', 'LC count, total value, average confirmation cost, quantity discharged, on time and delayed, by supplier.'],
  ['R7', 'Bank-wise LC Distribution Report', 'LC count, LC value and average confirmation cost by bank. Every bank is included.'],
  ['R8', 'Cycle time', 'Hours from TC email to trade confirmed, and days from vessel approval to LC pack approved.'],
  ['R9', 'Audit trail', 'Every user action with time, user, trade, and the old and new value of each edit.'],
  ['R10', 'Edited fields', 'Share of extracted fields that users edited, by document type and supplier.'],
  ['R11', 'Consolidated view', 'One row per bank tranche of every confirmed trade, with all dates from TC received to LC issued.'],
  ['R12', 'Supplier and bank comparison', 'Every supplier side by side, and every bank side by side, on LC count, value and cost.'],
].map(([id, name, covers]) => ({ id, name, covers, schedule: null, runs: [], failure: null, canRun: true }));
