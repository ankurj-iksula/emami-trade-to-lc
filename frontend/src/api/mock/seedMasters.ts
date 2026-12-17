// Purpose: demo master data for the mock adapter (suppliers, banks, commodities, ports,
// vessels, rules, users, roles, templates, audit). Live mode reads these from the API instead.
import type { AuditEntry, Bank, Commodity, MailboxSettings, Me, Port, Report, RoleMatrix, Rule, Supplier, Template, User, Vessel } from '../types';

export const me: Me = { name: 'Trade User', role: 'Trade', title: 'AVP Trade', initials: 'DG', isAdmin: true };
export const mailbox: MailboxSettings = { address: 'trade.automation@emamiagrotech.example', lastSync: '10:32', connected: true, emailsThisWeek: 7, thresholds: { high: 90, medium: 80 } };

const s = (id: string, name: string, short: string, country: string, banks: string[], lcType: string, trades: number, clauses: string[], status: Supplier['status'] = 'Active'): Supplier =>
  ({ id, name, short, country, banks, lcType, trades, status, clauses });
export const suppliers: Supplier[] = [
  s('adm', 'Northfield Commodities SA', 'ADM', 'Switzerland', ['ubi', 'ib', 'cbi'], 'Usance 180 days BL', 12, ['FOSFA 51 cl.2 and FOSFA 54 quality clause', 'Tank cleanliness clause (epoxy or stainless steel)', 'Surveyor: Cotecna or Intertek', 'B/L to order of the issuing bank', 'Beneficiary certificate (ADM Rolle format)']),
  s('avere', 'Avere Commodities SA', 'Avere', 'Switzerland', ['hdfc', 'axis'], 'Usance 120 days BL', 8, ['PORAM quality clause', 'Surveyor: SGS', 'B/L to order of the issuing bank', 'Beneficiary certificate']),
  s('viterra', 'Viterra BV', 'Viterra', 'Netherlands', ['icici', 'ubi'], 'Usance 180 days BL', 6, ['FOSFA 51 quality clause', 'Tank cleanliness clause', 'Surveyor: Intertek', 'B/L to order of the issuing bank', 'Beneficiary certificate', 'Weight final at load port']),
  s('mewah', 'Mewah Oils Sdn Bhd', 'Mewah', 'Malaysia', ['axis', 'hdfc', 'indusind'], 'UPAS 90 days', 5, ['PORAM quality clause', 'Surveyor: SGS', 'B/L to order of the issuing bank', 'Beneficiary certificate']),
  s('golden', 'Golden Agri International', 'Golden Agri', 'Singapore', ['dbs', 'hdfc'], 'Sight', 4, ['PORAM quality clause', 'Surveyor: SGS', 'B/L to order of the issuing bank']),
  s('cargill', 'Cargill International SA', 'Cargill', 'Switzerland', ['citi', 'hdfc'], 'Usance 180 days BL', 4, ['FOSFA 51 quality clause', 'Tank cleanliness clause', 'Surveyor: Cotecna', 'B/L to order of the issuing bank', 'Beneficiary certificate']),
  s('greenseed', 'Green Seed Trading DMCC', 'Green Seed', 'UAE', ['rbl', 'idfc'], 'Usance 90 days BL', 3, ['FOSFA quality clause', 'Surveyor: Intertek', 'B/L to order of the issuing bank']),
  s('bunge', 'Bunge Singapore Pte Ltd', 'Bunge', 'Singapore', ['ubi', 'axis'], 'Sight', 2, ['PORAM quality clause', 'Surveyor: SGS', 'B/L to order of the issuing bank', 'Beneficiary certificate']),
  s('cofco', 'Cofco International', 'Cofco', 'Switzerland', ['hsbc', 'icici'], 'Usance 120 days BL', 2, ['FOSFA 51 quality clause', 'Surveyor: Intertek'], 'Draft'),
  s('iffco', 'IFFCO Singapore', 'IFFCO', 'Singapore', ['sbi', 'hdfc'], 'Sight', 1, [], 'Draft'),
];

const b = (id: string, name: string, short: string, swift: string, branch: string, email: string, docs: number, form: Bank['form'], limitM: number, usedM: number, role: Bank['role'] = 'Issuing'): Bank =>
  ({ id, name, short, swift, branch, email, role, docs, form, limitM, usedM });
export const banks: Bank[] = [
  b('ubi', 'Union Bank of India', 'UBI', 'UBININBB', 'Industrial Finance Branch, Kolkata', 'trade@unionbankofindia.co.example', 10, 'Ready', 50, 18.5),
  b('ib', 'Indian Bank', 'IB', 'IDIBINBB', 'India Exchange Place, Kolkata', 'trade@indianbank.co.example', 11, 'Ready', 30, 8.5),
  b('cbi', 'Central Bank of India', 'CBI', 'CBININBB', 'N.S. Road, Kolkata', 'trade@centralbank.co.example', 12, 'Ready', 25, 5.6),
  b('axis', 'Axis Bank', 'Axis', 'AXISINBB', 'Park Street, Kolkata', 'trade.fin@axisbank.example', 11, 'Ready', 40, 0),
  b('hdfc', 'HDFC Bank', 'HDFC', 'HDFCINBB', 'Camac Street, Kolkata', 'trade@hdfcbank.example', 10, 'Blank form awaited', 60, 0),
  b('icici', 'ICICI Bank', 'ICICI', 'ICICINBB', 'JBS Haldane, Kolkata', 'tradeops@icicibank.example', 11, 'Blank form awaited', 55, 0),
  b('citi', 'Citi India', 'Citi', 'CITIINBB', 'Camac Street, Kolkata', 'tradesvc.in@citi.example', 11, 'Not started', 40, 0),
  b('bob', 'Bank of Baroda', 'BOB', 'BARBINBB', 'Kolkata', 'trade@bankofbaroda.example', 10, 'Blank form awaited', 20, 12.1),
  b('idfc', 'IDFC First Bank', 'IDFC', 'IDFBINBB', 'Kolkata', 'tradefin@idfcfirstbank.example', 11, 'Not started', 15, 3.7),
  b('indusind', 'IndusInd Bank', 'IndusInd', 'INDBINBB', 'Park Mansions, Kolkata', 'trade.fin@indusind.example', 10, 'Not started', 15, 0),
  b('dbs', 'DBS Bank India', 'DBS', 'DBSSINBB', 'Park Avenue, Kolkata', 'trade.in@dbs.example', 11, 'Not started', 20, 0),
  b('rbl', 'RBL Bank', 'RBL', 'RATNINBB', 'Park Street, Kolkata', 'trade.finance@rblbank.example', 10, 'Not started', 8, 0),
  b('hsbc', 'HSBC India', 'HSBC', 'HSBCINBB', 'Stephen Court, Kolkata', 'tradein@hsbc.co.example', 12, 'Not started', 30, 0),
  b('sbi', 'State Bank of India, London', 'SBI London', 'SBINGB2L', '15 King Street, London', 'trade1.sbiuk@statebank.example', 0, 'Not needed', 0, 0, 'Reimbursing'),
  b('zkb', 'Zurcher Kantonalbank', 'ZKB', 'ZKBKCHZZ80A', 'Zurich', 'trade@zkb.example', 0, 'Not needed', 0, 0, 'Confirming'),
];

export const commodities: Commodity[] = [
  { id: 'cdsbo', code: 'CDSBO', hs: '15071000', name: 'Crude Degummed Soybean Oil (edible grade)', origins: 'Argentina, Brazil', spec: 'FOSFA 51 cl.2 / 54' },
  { id: 'cpo', code: 'CPO', hs: '15111000', name: 'Crude Palm Oil', origins: 'Indonesia, Malaysia, Thailand', spec: 'PORAM' },
  { id: 'rbdpl', code: 'RBDPL', hs: '15119010', name: 'Refined Bleached Deodorised Palm Olein', origins: 'Indonesia, Malaysia', spec: 'PORAM / FOSFA' },
  { id: 'sfo', code: 'SFO', hs: '15121110', name: 'Crude Sunflower Oil', origins: 'Ukraine, Russia, Argentina', spec: 'FOSFA' },
];

export const ports: Port[] = [
  { id: 'kandla', name: 'Kandla (Deendayal)', country: 'India', type: 'Discharge', draft: 10.7, isps: true },
  { id: 'haldia', name: 'Haldia', country: 'India', type: 'Discharge', draft: 9.0, isps: true },
  { id: 'krishnapatnam', name: 'Krishnapatnam', country: 'India', type: 'Discharge', draft: 17.0, isps: true },
  { id: 'sanlorenzo', name: 'San Lorenzo', country: 'Argentina', type: 'Load', draft: 10.5, isps: true },
  { id: 'paranagua', name: 'Paranagua', country: 'Brazil', type: 'Load', draft: 13.0, isps: true },
  { id: 'rosario', name: 'Rosario', country: 'Argentina', type: 'Load', draft: 10.0, isps: true },
  { id: 'dumai', name: 'Dumai', country: 'Indonesia', type: 'Load', draft: 12.5, isps: true },
];

const v = (imo: string, name: string, flag: string, built: number, dwt: number, tankCbm: number, draft: number, cls: string, pi: string, coating: string, last3: string[], owner: string, priorNames: string, drydock: string, sire: string, tradesWithEmami: number, pump: string, loa: string): Vessel =>
  ({ imo, name, flag, built, dwt, tankCbm, draft, cls, inClass: true, pi, piIG: true, coating, isps: true, sanctions: 'Clear', last3, cleanLast3: true, owner, priorNames, drydock, piCover: 'USD 1 bn', sire, tradesWithEmami, pump, loa, heating: 'Yes', extra: [] });
export const vessels: Vessel[] = [
  v('9283047', 'MT Aurora', 'Croatia', 2004, 47201, 52300, 12.6, 'DNV', 'Gard', 'Epoxy', ['Soy oil', 'Palm oil', 'Sunflower oil'], 'Tankerska Plovidba d.d.', 'Ex Dubrovnik (2018)', 'Mar 2024', '22 Feb 2025', 3, '3,500 MT per hour', '183.0 / 32.2 m'),
  v('9412366', 'MT Stena Polaris', 'Comoros', 2010, 49990, 54100, 10.2, 'Lloyds Register', 'Skuld', 'Stainless steel', ['Palm oil', 'Palm olein', 'Soy oil'], 'Stena Bulk AB', 'None', 'Aug 2023', '14 Jan 2025', 5, '3,000 MT per hour', '183.2 / 32.2 m'),
  v('9512384', 'MT FSL Hamburg', 'Liberia', 2011, 50200, 53800, 11.0, 'ABS', 'UK P&I', 'Epoxy', ['Palm oil', 'Soy oil', 'Palm oil'], 'FSL Asset Management', 'None', 'Nov 2023', '09 Mar 2025', 2, '3,200 MT per hour', '183.0 / 32.2 m'),
  v('9612503', 'MT Bow Pioneer', 'Norway', 2013, 43000, 47600, 10.5, 'DNV', 'Gard', 'Stainless steel', ['Soy oil', 'Sunflower oil', 'Palm oil'], 'Odfjell SE', 'None', 'Apr 2024', '02 Apr 2025', 4, '2,800 MT per hour', '182.8 / 32.2 m'),
  v('9719627', 'MT Histria Tiger', 'Romania', 2016, 52300, 56200, 11.8, 'RINA', 'American Club', 'Epoxy', ['Palm oil', 'Palm oil', 'Soy oil'], 'Histria Shipmanagement', 'None', 'Jun 2024', '18 Apr 2025', 1, '3,300 MT per hour', '183.0 / 32.2 m'),
];

export const rules: Rule[] = [
  { id: 'age', name: 'Vessel age', on: true, limit: 20, max: 30, crit: 'Under {limit} years. From {limit} to {max} years the vessel is accepted with war risk charges.' },
  { id: 'class', name: 'Classification', on: true, crit: 'IACS member class society and in class.' },
  { id: 'cargo', name: 'Last 3 cargoes', on: true, crit: 'Clean and unleaded edible cargoes.' },
  { id: 'capacity', name: 'Capacity against trade quantity', on: true, crit: 'Deadweight covers the trade quantity plus tolerance.' },
  { id: 'pi', name: 'P&I insurance', on: true, crit: 'Member of an International Group P&I club.' },
  { id: 'coating', name: 'Tank coating', on: true, crit: 'Epoxy or stainless steel for edible oils.' },
  { id: 'isps', name: 'ISPS Code', on: true, crit: 'Valid International Ship Security Certificate.' },
  { id: 'sanctions', name: 'Sanctions screening', on: true, crit: 'No OFAC, EU or UK match.' },
  { id: 'draft', name: 'Draft against discharge port', on: true, crit: 'Vessel draft within the port maximum. Above it, lightering must be arranged.' },
];

export const users: User[] = [
  { id: 'u1', name: 'Trade User', email: 'trade.user@emamiagrotech.example', role: 'Trade', title: 'AVP Trade', last: '17 Dec 2026, 09:32', active: true },
  { id: 'u2', name: 'Treasury User', email: 'treasury.user@emamiagrotech.example', role: 'Finance', title: 'VP Finance', last: '17 Dec 2026, 08:15', active: true },
  { id: 'u3', name: 'Trade Approver', email: 'trade.approver@emamiagrotech.example', role: 'Import and export', title: 'AVP Import/Export', last: '16 Dec 2026, 18:44', active: true },
  { id: 'u4', name: 'Treasury Team', email: 'treasury@emamiagrotech.example', role: 'Treasury', title: 'Treasury', last: '17 Dec 2026, 10:01', active: true },
  { id: 'u5', name: 'Audit', email: 'audit@emamiagrotech.example', role: 'Audit (read only)', title: 'Internal audit', last: '15 Dec 2026, 14:22', active: true },
];

export const roleMatrix: RoleMatrix = {
  roles: ['Trade', 'Import and export', 'Treasury', 'Finance', 'Audit (read only)', 'Administrator'],
  areas: [
    { area: 'Mailbox and document review', access: ['edit', 'edit', 'view', 'view', 'view', 'edit'] },
    { area: 'Step 1 and 2: trade confirmation and contract', access: ['edit', 'view', 'view', 'view', 'view', 'edit'] },
    { area: 'Step 3: vessel and compliance', access: ['edit', 'edit', 'view', 'view', 'view', 'edit'] },
    { area: 'Step 4: bank allocation and RFQ', access: ['view', 'view', 'edit', 'edit', 'view', 'edit'] },
    { area: 'Step 5: LC application and email to bank', access: ['edit', 'edit', 'view', 'view', 'view', 'edit'] },
    { area: 'MIS reports and Excel export', access: ['edit', 'edit', 'edit', 'edit', 'view', 'edit'] },
    { area: 'Admin: masters, templates and rules', access: ['none', 'none', 'none', 'view', 'view', 'edit'] },
  ],
};

export const templates: Template[] = [
  { id: 'rfq', name: 'RFQ to bank', used: 'Step 4, sent to each allocated bank', subject: 'RFQ: {trade} - USD {amount} - {commodity}',
    body: 'Dear {bank_contact},\n\nPlease quote your financing terms for the LC below.\n\nApplicant: Emami Agrotech Ltd\nBeneficiary: {supplier}\nCommodity: {commodity}, {qty} MT\nLC amount: USD {amount}\nTenor: {tenor}\n\nPlease reply with the funding code, confirmation cost, tenor and margin.\n\nRegards,\nTreasury, Emami Agrotech Ltd' },
  { id: 'pack', name: 'LC pack to bank', used: 'Step 5, sent with the LC application pack', subject: 'LC application: {trade} - {supplier} - USD {amount}',
    body: 'Dear Sir or Madam,\n\nPlease find attached our application for an irrevocable documentary LC for USD {amount} in favour of {supplier}, with the supporting declarations.\n\nKindly debit our current account {account} for your charges.\n\nRegards,\n{user}\nEmami Agrotech Ltd' },
];

export const audit: AuditEntry[] = [
  { t: '17 Dec 2026 10:32', who: 'System', what: 'Mailbox sync: 7 new emails classified', ref: 'Mailbox' },
  { t: '17 Dec 2026 09:15', who: 'Trade User', what: 'Approved bank allocation 2,000 / 1,500 / 1,500 MT', ref: 'T-208' },
  { t: '16 Dec 2026 18:02', who: 'Trade Approver', what: 'Approved vessel MT Aurora with war risk and lightering conditions', ref: 'T-208' },
  { t: '16 Dec 2026 16:40', who: 'Trade User', what: 'Accepted origin variance: contract origin wider than TC', ref: 'T-208' },
  { t: '16 Dec 2026 11:20', who: 'Treasury User', what: 'Changed rule: vessel age limit 20 years', ref: 'Admin' },
  { t: '15 Dec 2026 14:22', who: 'Audit', what: 'Exported R9 Audit trail to Excel', ref: 'MIS' },
];

export const reports: Report[] = [
  ['R1', 'Trade confirmations register', 'Every TC received, with extraction status, confidence and supplier.'],
  ['R2', 'Sales contract reconciliation', 'Variance log between TC and contract for every trade.'],
  ['R3', 'Vessel compliance log', 'Every nomination with Q88 data and the check results.'],
  ['R4', 'Financing quotes', 'Every RFQ sent and reply received, by bank and vessel.'],
  ['R5', 'LC register', 'Bank-wise allocation, tenor, maturity and status.'],
  ['R6', 'Supplier volume and cost', 'Year to date by supplier, with average confirmation cost.'],
  ['R7', 'Bank concentration', 'Exposure against limit and maturity ladder by bank.'],
  ['R8', 'Cycle time', 'Days from TC to LC per supplier and per step.'],
  ['R9', 'Audit trail', 'Every user action with time, user and trade.'],
  ['R10', 'Exceptions and variances', 'Low-confidence fields, contract variances and vessel flags.'],
].map(([id, name, covers]) => ({ id, name, covers }));
