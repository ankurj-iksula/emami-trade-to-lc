// Purpose: demo data for steps 1 to 3: the stored documents, the extracted TC, contract and Q88
// fields, decisions on differences, pending revisions, vessel nominations and the vessel timeline.
// Every state the BRD needs has one trade: T-208 is the BRD sample (Northfield, 5,000 MT CDSBO, MT Aurora).
// Scope: demo only. area123.ts copies this into its own store at start.
import type { ContractKey } from '@/api/domain';
import { CONTRACT_GROUPS, CONTRACT_CLAUSES, type Q88Key, type TcKey } from '@/api/rules/fields';
import type { ManualLine, Nomination, StoredDoc, TcField, VarDecision, VesselEvent } from '@/api/types';

/** The group each TC field is shown in on the review screen. */
export const TC_GROUP: Record<TcKey, string> = {
  tcNumber: 'Reference', tradeDate: 'Reference', seller: 'Parties', buyer: 'Parties', broker: 'Parties',
  commodity: 'Goods', commodityMaster: 'Goods', quality: 'Goods', origin: 'Goods',
  quantity: 'Quantity and price', tolerance: 'Quantity and price', price: 'Quantity and price', basis: 'Quantity and price',
  shipmentFrom: 'Shipment and payment', shipmentTo: 'Shipment and payment', destination: 'Shipment and payment', payment: 'Shipment and payment',
};
/** The group each vessel field is shown in. */
export const Q88_GROUP: Record<Q88Key, string> = {
  vesselName: 'Vessel', imo: 'Vessel', emailImo: 'Vessel', flag: 'Vessel', built: 'Vessel', dwt: 'Vessel',
  capacityCbm: 'Capacity', capacityMt: 'Capacity', classSociety: 'Class and insurance', piClub: 'Class and insurance', piExpiry: 'Class and insurance',
  hmInsurer: 'Class and insurance', hmExpiry: 'Class and insurance', demurrage: 'Voyage', dischargePort: 'Voyage', contractRef: 'Voyage', eta: 'Voyage',
};
export const groupOf = (doc: 'tc' | 'contract' | 'q88', key: string) =>
  doc === 'tc' ? TC_GROUP[key as TcKey] ?? 'Other' : doc === 'q88' ? Q88_GROUP[key as Q88Key] ?? 'Other'
    : key in CONTRACT_CLAUSES ? 'Clause text' : CONTRACT_GROUPS[key as ContractKey] ?? 'Other';

type Row = [key: string, value: string, confidence: number, extra?: Partial<TcField>];
/** Builds extracted fields. checked: the user already checked them (steps done). */
export const build = (doc: 'tc' | 'contract' | 'q88', rows: Row[], checked = false): TcField[] =>
  rows.map(([key, value, confidence, extra]) => ({
    group: groupOf(doc, key), key, value, original: value, confidence: value ? confidence : 0,
    edited: false, checked, found: value !== '', ...extra,
  }));

export interface Decision { decision: VarDecision; note: string; by: string; at: string }
export interface Revision { kind: 'tc' | 'contract'; mailId: string; receivedAt: string; values: Record<string, string> }
export interface NomSeed extends Pick<Nomination, 'id' | 'receivedAt' | 'q88Doc' | 'linkState' | 'status' | 'decidedBy' | 'decidedAt' | 'reason'> { fields: TcField[] }
export interface Seed123 {
  docs: StoredDoc[]; tc: TcField[]; contract: TcField[]; noTc?: boolean;
  lines?: Record<string, ManualLine['state']>;
  decisions?: Record<string, Decision>; revision?: Revision | null;
  nominations?: NomSeed[]; accepted?: Record<string, string>; events?: VesselEvent[]; closed?: boolean;
}

const doc = (id: string, kind: StoredDoc['kind'], fileName: string, source: StoredDoc['source'], receivedAt: string, mailId: string | null, scanned = false, extraction: StoredDoc['extraction'] = 'read'): StoredDoc =>
  ({ id, kind, fileName, source, scanned, extraction, receivedAt, mailId });
const worked = (raw: string): Partial<TcField> => ({ worked: true, raw });

// ---- T-208: the BRD sample (Northfield Commodities SA) ---------------------------------------

const tc208 = build('tc', [
  ['tcNumber', 'NF/TC/0208/25', 99], ['tradeDate', '13 Aug 2025', 98],
  ['seller', 'Northfield Commodities SA', 97], ['buyer', 'Emami Agrotech Ltd', 99], ['broker', 'Harbour Line Brokers Pte Ltd', 96],
  ['commodity', 'CDSBO', 96], ['commodityMaster', 'cdsbo', 100, { raw: 'cdsbo' }], ['origin', 'Argentine origin', 88],
  ['quantity', '5,000 MT', 98], ['tolerance', '+/- 2%', 95], ['price', 'USD 1,168.00 per MT', 98],
  ['shipmentFrom', '01 Aug 2025', 90, worked("AUG '25")], ['shipmentTo', '31 Aug 2025', 90, worked("AUG '25")],
  ['destination', 'Kandla', 97], ['payment', 'LC', 94],
], true);
const contract208 = build('contract', [
  ['contractNo', '520/10000001', 97], ['beneficiaryName', 'Northfield Commodities SA', 96], ['beneficiaryAddress', '14 Quai du Mont-Blanc, 1201 Geneva, Switzerland', 91],
  ['commodity', 'Crude Degummed Soybean Oil of edible grade, in bulk', 95], ['quality', 'FOSFA 51', 93], ['origin', 'Any South American origin', 94],
  ['quantity', '5,000 MT', 98], ['tolerance', "2% more or less at seller's option", 95],
  ['loadPort', 'San Lorenzo, Argentina', 88], ['dischargePort', 'Kandla, India', 96], ['parity', 'CNF 1 safe port, 1 safe berth Kandla, India', 95],
  ['shipmentFrom', '01 Aug 2025', 97], ['latestShipment', '31 Aug 2025', 97],
  ['extensionClause', 'The shipment period may be extended for load port delays. The LC is then extended the same way.', 86],
  ['partialShipment', '', 0], ['transhipment', 'Not allowed', 90],
  ['price', 'USD 1,168.00 per MT', 98], ['payment', 'Irrevocable, confirmed LC at sight', 95], ['lcForm', 'Irrevocable, confirmed, at sight', 92],
  ['advisingBank', 'A first class bank nominated by the seller', 87], ['expiryRule', 'At least 60 days after the last day of shipment', 90],
  ['expiryPlace', 'Country of the advising bank', 88], ['lcAmountTolerance', 'The LC amount includes the 2% tolerance', 91],
  ['arbitration', 'FOSFA rules of arbitration and appeal, London', 94], ['law', 'English law', 93],
  ['clause.lcDeadline', "Within 5 banking days of the seller's notice of the vessel ETA at the load port", 84],
  ['clause.insurance', 'Covered by the buyer', 92], ['clause.discharge', '100 MT per running hour. Demurrage as per charter party.', 85],
  ['clause.documents', 'Full set of clean on board bills of lading, commercial invoice, certificates of origin, weight and quality', 88],
], true);

const aurora = build('q88', [
  ['vesselName', 'MT Aurora', 98], ['imo', '9100009', 99], ['emailImo', '9100009', 97], ['flag', 'Croatia', 96], ['built', '2010', 95], ['dwt', '51,500', 90],
  ['capacityCbm', '48,650', 96], ['capacityMt', '', 0], ['classSociety', 'Bureau Veritas', 97],
  ['piClub', 'Gard P and I', 95], ['piExpiry', '27 Feb 2026', 96], ['hmInsurer', '', 0], ['hmExpiry', '', 0],
  ['demurrage', '', 0], ['dischargePort', 'Kandla', 97], ['contractRef', 'Ref Ctr 10000001', 92], ['eta', '20 Aug 2025', 93],
], true);

// ---- T-218: scanned TC read with OCR, body differs from the PDF, a field not found ---------

const tc218 = build('tc', [
  ['tcNumber', 'EMA-TC-AUG25-218', 97], ['tradeDate', '20 Aug 2025', 95],
  ['seller', 'Bayline Singapore Pte Ltd', 96], ['buyer', 'Emami Agrotech Ltd', 98], ['broker', 'Direct, no broker', 90],
  ['commodity', 'CDSBO', 95], ['commodityMaster', '', 0, { raw: 'cdsbo' }], ['origin', 'Brazil', 93],
  ['quantity', '6,000 MT', 93, { bodyValue: '6,500 MT' }], ['tolerance', '+/- 2%', 91],
  ['price', 'USD 1,165.00 per MT', 71, { raw: 'USD 1,165 / 1,156 PMT, amended by hand' }],
  ['shipmentFrom', '01 Sep 2025', 90, worked("SEP '25")], ['shipmentTo', '30 Sep 2025', 90, worked("SEP '25")],
  ['destination', 'Kandla', 96], ['payment', '', 0],
]);

// ---- T-211: the TC is too poor to read; the user types the terms ---------------------------

const tc211 = build('tc', (['tcNumber', 'tradeDate', 'seller', 'buyer', 'commodity', 'commodityMaster', 'origin', 'quantity', 'tolerance', 'price', 'shipmentFrom', 'shipmentTo', 'destination', 'payment'] as TcKey[])
  .map((k): Row => [k, '', 0]));

// ---- T-214: contract received with differences, and a revised TC waiting -------------------

const tc214 = build('tc', [
  ['tcNumber', 'EMA-TC-AUG25-214', 98], ['tradeDate', '19 Aug 2025', 98], ['seller', 'Averna Commodities SA', 97], ['buyer', 'Emami Agrotech Ltd', 99],
  ['broker', 'Direct, no broker', 92], ['commodity', 'RBD Palm Olein IV 56', 95], ['commodityMaster', 'rbdpl', 100, { raw: 'rbdpl' }], ['quality', 'PORAM', 92],
  ['origin', 'Malaysia', 96], ['quantity', '3,500 MT', 98], ['tolerance', '+/- 2%', 96], ['price', 'USD 1,020.00 per MT', 98],
  ['shipmentFrom', '15 Sep 2025', 96], ['shipmentTo', '15 Oct 2025', 96], ['destination', 'Haldia', 97], ['payment', 'LC, usance 120 days', 95],
], true);
const contract214 = build('contract', [
  ['contractNo', 'AVC-25-0914', 98], ['beneficiaryName', 'Averna Commodities SA', 97], ['beneficiaryAddress', '', 0],
  ['commodity', 'RBD Palm Olein IV 56', 96], ['quality', 'PORAM standard specification', 90], ['origin', 'Malaysia and/or Indonesia', 93],
  ['quantity', '3,500 MT', 98], ['tolerance', "5% more or less at seller's option", 94],
  ['loadPort', 'Port Klang or Pasir Gudang, Malaysia', 89], ['dischargePort', 'Haldia, India', 96], ['parity', 'CNF 1 safe port Haldia, India', 94],
  ['shipmentFrom', '15 Sep 2025', 97], ['latestShipment', '15 Oct 2025', 97], ['extensionClause', '', 0], ['partialShipment', 'Allowed', 88], ['transhipment', 'Not allowed', 90],
  ['price', 'USD 1,020.00 per MT', 98], ['payment', 'Irrevocable LC, usance 90 days from the bill of lading date', 93], ['lcForm', 'Irrevocable, usance 90 days', 76],
  ['advisingBank', '', 0], ['expiryRule', '21 days after the bill of lading date', 84], ['expiryPlace', 'Switzerland', 82],
  ['lcAmountTolerance', 'LC amount 5% more or less', 79], ['arbitration', 'PORAM rules, Kuala Lumpur', 92], ['law', '', 0],
  ['clause.lcDeadline', 'Within 7 days of the contract date', 81], ['clause.insurance', 'Covered by the buyer', 90],
]);

// ---- T-441: contract only, no TC; each line is reviewed on its own -------------------------

const contract441 = build('contract', [
  ['contractNo', 'BCS-25-IDN-CPO-441', 96], ['beneficiaryName', 'Bayline Singapore Pte Ltd', 95], ['beneficiaryAddress', '', 0],
  ['commodity', 'Crude Palm Oil (CPO)', 94], ['quality', 'PORAM standard, FFA max 5%', 89], ['origin', 'Indonesia', 92],
  ['quantity', '6,000 MT', 97], ['tolerance', '+/- 2% at seller option', 92], ['price', 'USD 985.00 per MT, amended by hand', 72],
  ['parity', 'CNF Kandla, India', 96], ['payment', 'Irrevocable LC at sight, 100%', 93],
  ['loadPort', 'Belawan, Dumai or Lubuk Gaung, Indonesia', 90], ['dischargePort', 'Kandla (Deendayal), India', 98],
  ['shipmentFrom', '01 Aug 2025', 97], ['latestShipment', '31 Aug 2025', 97], ['arbitration', 'PORAM rules, Kuala Lumpur', 85], ['law', '', 0],
]);

// ---- T-223: vessel under review, contract link to confirm, revised contract waiting --------

const tcPlain = (tcNo: string, seller: string, com: string, master: string, origin: string, qty: string, price: string, from: string, to: string, dest: string, pay: string) =>
  build('tc', [['tcNumber', tcNo, 98], ['seller', seller, 97], ['buyer', 'Emami Agrotech Ltd', 99], ['commodity', com, 95], ['commodityMaster', master, 100, { raw: master }],
    ['origin', origin, 95], ['quantity', qty, 98], ['tolerance', '+/- 2%', 95], ['price', price, 97], ['shipmentFrom', from, 96], ['shipmentTo', to, 96], ['destination', dest, 96], ['payment', pay, 95]], true);
const contractPlain = (no: string, seller: string, com: string, origin: string, qty: string, price: string, from: string, to: string, dest: string, pay: string, checked = true) =>
  build('contract', [['contractNo', no, 97], ['beneficiaryName', seller, 96], ['beneficiaryAddress', '', 0], ['commodity', com, 95], ['quality', 'FOSFA 51', 92], ['origin', origin, 94],
    ['quantity', qty, 98], ['tolerance', "2% more or less at seller's option", 95], ['loadPort', '', 0], ['dischargePort', dest, 96], ['parity', `CNF ${dest}`, 94],
    ['shipmentFrom', from, 97], ['latestShipment', to, 97], ['extensionClause', '', 0], ['partialShipment', 'Not allowed', 88], ['transhipment', 'Not allowed', 88],
    ['price', price, 98], ['payment', pay, 94], ['lcForm', 'Irrevocable', 90], ['advisingBank', '', 0], ['expiryRule', '21 days after the bill of lading date', 88],
    ['expiryPlace', 'India', 85], ['lcAmountTolerance', 'Includes the tolerance', 86], ['arbitration', 'FOSFA rules, London', 93], ['law', 'English law', 92]], checked);

const polaris = (contractRef: string, received: string): TcField[] => build('q88', [
  ['vesselName', 'MT Star Polaris', 97], ['imo', '9412366', 98], ['emailImo', '9412368', 96], ['flag', 'Comoros', 95], ['built', '2010', 96], ['dwt', '49,990', 78],
  ['capacityCbm', '54,100', 94], ['capacityMt', '', 0], ['classSociety', 'Lloyds Register', 93],
  ['piClub', 'Skuld', 95], ['piExpiry', '27 Feb 2026', 92], ['hmInsurer', '', 0], ['hmExpiry', '', 0],
  ['demurrage', '', 0], ['dischargePort', 'Kandla', 96], ['contractRef', contractRef, 90], ['eta', received, 94],
]);

/** A nomination email with no Q88 yet: only the email values are known. */
const noQ88 = (name: string, emailImo: string, ref: string, port: string, eta: string): TcField[] => build('q88', [
  ['vesselName', name, 96], ['imo', '', 0], ['emailImo', emailImo, 94], ['flag', '', 0], ['built', '', 0], ['dwt', '', 0], ['capacityCbm', '', 0], ['capacityMt', '', 0],
  ['classSociety', '', 0], ['piClub', '', 0], ['piExpiry', '', 0], ['hmInsurer', '', 0], ['hmExpiry', '', 0], ['demurrage', '', 0],
  ['dischargePort', port, 93], ['contractRef', ref, 90], ['eta', eta, 92],
]);

export const seed: Record<string, Seed123> = {
  'T-208': {
    docs: [
      doc('att-1', 'trade_confirmation', 'NF-TC-0208-25.pdf', 'pdf', '13 Aug 2025 09:12', 'eml-1'),
      doc('att-11', 'trade_confirmation', 'NF-TC-0208-25.pdf', 'pdf', '15 Aug 2025 10:02', 'eml-11'),
      doc('att-8', 'sales_contract', '520-10000001_Northfield_contract.pdf', 'pdf', '18 Aug 2025 11:30', 'eml-8', true),
      doc('att-9', 'q88', 'Q88_Aurora.docx', 'docx', '19 Aug 2025 09:40', 'eml-9'),
    ],
    tc: tc208, contract: contract208,
    decisions: {
      Commodity: { decision: 'accepted', note: 'CDSBO is the short name of Crude Degummed Soybean Oil. Same product.', by: 'Trade User', at: '18 Aug 2025 15:10' },
      Origin: { decision: 'accepted', note: 'Argentina is inside any South American origin. The LC follows the contract wording.', by: 'Trade User', at: '18 Aug 2025 15:12' },
      'Payment terms': { decision: 'accepted', note: 'The contract gives the LC in more detail. This is the LC we agreed.', by: 'Trade User', at: '18 Aug 2025 15:14' },
    },
    nominations: [{ id: 'nom-1', receivedAt: '19 Aug 2025 09:40', q88Doc: 'att-9', linkState: 'confirmed', status: 'approved', decidedBy: 'Trade Approver', decidedAt: '20 Aug 2025 16:02', fields: aurora }],
    accepted: {
      capacity: '48,650 cubic metres is well above 5,100 MT of soybean oil.',
      insurance: 'The owners confirmed hull and machinery cover by email on 19 Aug 2025.',
      class: 'Bureau Veritas is an IACS member.',
      age: 'Built 2010. Within the age Emami accepts today.',
      demurrage: 'Demurrage is as per the charter party. Checked by hand.',
    },
    events: [
      { id: 'ev-1', t: '19 Aug 2025 09:40', from: 'operations@northfield.example', what: 'Vessel nomination: MT Aurora for 5,000 MT CDSBO to Kandla', kind: 'nomination', mailId: 'eml-9' },
      { id: 'ev-2', t: '22 Aug 2025 16:05', from: 'operations@northfield.example', what: 'ETD San Lorenzo 23 Aug 2025', kind: 'etd' },
      { id: 'ev-3', t: '24 Aug 2025 10:15', from: 'operations@northfield.example', what: 'ETA Kandla 06 Sep 2025 10:00', kind: 'eta' },
      { id: 'ev-4', t: '07 Sep 2025 18:45', from: 'agency@kandlaship.example', what: 'Discharge at Kandla, first part', kind: 'discharge', qtyMt: 1400, port: 'Kandla' },
      { id: 'ev-5', t: '09 Sep 2025 11:20', from: 'agency@kandlaship.example', what: 'Discharge completed at Kandla', kind: 'discharge', qtyMt: 3586.42, port: 'Kandla' },
    ],
  },
  'T-218': {
    docs: [doc('att-2', 'trade_confirmation', 'EMA-TC-AUG25-218_signed.pdf', 'pdf', '20 Aug 2025 08:47', 'eml-2', true, 'partial')],
    tc: tc218, contract: [],
  },
  'T-211': {
    docs: [doc('att-10', 'trade_confirmation', 'TC_Golden_Agri_CPO_scan.pdf', 'pdf', '18 Aug 2025 16:05', 'eml-10', true, 'unreadable')],
    tc: tc211, contract: [],
  },
  'T-214': {
    docs: [
      doc('att-14', 'trade_confirmation', 'EMA-TC-AUG25-214.pdf', 'pdf', '19 Aug 2025 10:20', null),
      doc('att-3', 'sales_contract', 'AVC-25-0914.pdf', 'pdf', '20 Aug 2025 09:41', 'eml-3'),
      doc('att-12', 'trade_confirmation', 'EMA-TC-AUG25-214_REVISED.pdf', 'pdf', '20 Aug 2025 12:30', 'eml-12'),
    ],
    tc: tc214, contract: contract214,
    revision: { kind: 'tc', mailId: 'eml-12', receivedAt: '20 Aug 2025 12:30', values: { price: 'USD 1,015.00 per MT' } },
  },
  'T-441': {
    docs: [doc('att-4', 'sales_contract', 'BCS-25-IDN-CPO-441.pdf', 'upload', '18 Aug 2025 12:31', null)],
    tc: [], contract: contract441, noTc: true,
    lines: { contractNo: 'approved', beneficiaryName: 'approved', quantity: 'approved' },
  },
  'T-223': {
    docs: [
      doc('att-15', 'trade_confirmation', 'SI25-VER-EAL-AUG-223.pdf', 'body', '12 Aug 2025 09:55', null),
      doc('att-16', 'sales_contract', 'VER-SC-77120.pdf', 'pdf', '13 Aug 2025 10:10', null),
      doc('att-5', 'q88', 'Q88_Star_Polaris.pdf', 'pdf', '20 Aug 2025 12:02', 'eml-5'),
      doc('att-13', 'sales_contract', 'VER-SC-77120_REV1.pdf', 'pdf', '21 Aug 2025 09:05', 'eml-13'),
    ],
    tc: tcPlain('SI25-VER-EAL-AUG-223', 'Verdania BV', 'CDSBO', 'cdsbo', 'Argentina', '4,000 MT', 'USD 1,170.00 per MT', '01 Sep 2025', '30 Sep 2025', 'Kandla', 'LC, usance 180 days'),
    contract: contractPlain('VER-SC-77120', 'Verdania BV', 'CDSBO', 'Argentina', '4,000 MT', 'USD 1,170.00 per MT', '01 Sep 2025', '30 Sep 2025', 'Kandla', 'LC, usance 180 days'),
    revision: { kind: 'contract', mailId: 'eml-13', receivedAt: '21 Aug 2025 09:05', values: { latestShipment: '15 Oct 2025' } },
    nominations: [{ id: 'nom-2', receivedAt: '20 Aug 2025 08:30', q88Doc: 'att-5', linkState: 'auto', status: 'pending', fields: polaris('Ref Ctr VER-SC-77120', '12 Sep 2025') }],
    events: [{ id: 'ev-6', t: '20 Aug 2025 08:30', from: 'execution@verdania.example', what: 'Vessel nomination: MT Star Polaris for 4,000 MT CDSBO to Kandla', kind: 'nomination', mailId: 'eml-4' }],
  },
  'T-216': {
    docs: [
      doc('att-17', 'trade_confirmation', 'SI25-CAR-EAL-AUG-216.pdf', 'pdf', '08 Aug 2025 11:03', null),
      doc('att-18', 'sales_contract', 'CIS-25-30188.pdf', 'pdf', '09 Aug 2025 09:20', null),
      doc('att-19', 'q88', 'Q88_Bow_Pioneer.pdf', 'pdf', '10 Aug 2025 14:00', null),
    ],
    tc: tcPlain('SI25-CAR-EAL-AUG-216', 'Carrow International SA', 'CDSBO', 'cdsbo', 'Brazil', '4,200 MT', 'USD 1,176.00 per MT', '01 Aug 2025', '31 Aug 2025', 'Kandla', 'LC, usance 180 days'),
    contract: contractPlain('CIS-25-30188', 'Carrow International SA', 'CDSBO', 'Brazil', '4,200 MT', 'USD 1,176.00 per MT', '01 Aug 2025', '31 Aug 2025', 'Kandla', 'LC, usance 180 days'),
    nominations: [{ id: 'nom-3', receivedAt: '10 Aug 2025 14:00', q88Doc: 'att-19', linkState: 'confirmed', status: 'approved', decidedBy: 'Trade User', decidedAt: '11 Aug 2025 12:30', fields: build('q88', [
      ['vesselName', 'MT Blue Pioneer', 98], ['imo', '9612503', 99], ['emailImo', '9612503', 97], ['flag', 'Norway', 96], ['built', '2013', 97], ['dwt', '43,000', 95],
      ['capacityCbm', '47,600', 95], ['capacityMt', '43,000', 92], ['classSociety', 'DNV', 97], ['piClub', 'Gard P and I', 96], ['piExpiry', '27 Feb 2026', 95],
      ['hmInsurer', 'Hull underwriters, Oslo', 90], ['hmExpiry', '31 Dec 2025', 91], ['demurrage', 'USD 21,000 per day', 88],
      ['dischargePort', 'Kandla', 97], ['contractRef', 'Ref Ctr CIS-25-30188', 94], ['eta', '13 Aug 2025', 93]], true) }],
    accepted: { class: 'DNV is an IACS member.', age: 'Built 2013. Checked by hand.', demurrage: 'USD 21,000 per day is in line with the market. Checked by hand.' },
    events: [
      { id: 'ev-7', t: '10 Aug 2025 14:00', from: 'execution@carrow.example', what: 'Vessel nomination: MT Blue Pioneer for 4,200 MT CDSBO to Kandla', kind: 'nomination' },
      { id: 'ev-8', t: '18 Aug 2025 07:30', from: 'execution@carrow.example', what: 'ETD Paranagua 18 Aug 2025', kind: 'etd' },
      { id: 'ev-9', t: '21 Aug 2025 15:10', from: 'agency@kandlaship.example', what: 'ETA Kandla 10 Sep 2025 06:00', kind: 'eta' },
      { id: 'ev-10', t: '22 Aug 2025 09:15', from: 'execution@carrow.example', what: 'The owners advise a change of discharge port to Haldia', kind: 'portChange', port: 'Haldia', accepted: false, mailId: 'eml-21' },
    ],
  },
  'T-226': {
    docs: [
      doc('att-20', 'trade_confirmation', 'SI25-MER-EAL-AUG-226.pdf', 'pdf', '11 Aug 2025 10:40', null),
      doc('att-21', 'sales_contract', 'MOS-25-CPO-1180.pdf', 'pdf', '12 Aug 2025 15:05', null),
      doc('att-6', 'q88', 'Q88_FSL_Hamburg.pdf', 'pdf', '19 Aug 2025 13:15', 'eml-15'),
    ],
    tc: tcPlain('SI25-MER-EAL-AUG-226', 'Meranti Oils Sdn Bhd', 'CPO', 'cpo', 'Malaysia', '5,000 MT', 'USD 990.00 per MT', '01 Sep 2025', '30 Sep 2025', 'Haldia', 'LC at sight'),
    contract: contractPlain('MOS-25-CPO-1180', 'Meranti Oils Sdn Bhd', 'CPO', 'Malaysia', '5,000 MT', 'USD 990.00 per MT', '01 Sep 2025', '30 Sep 2025', 'Haldia', 'LC at sight'),
    nominations: [
      { id: 'nom-4', receivedAt: '19 Aug 2025 13:15', q88Doc: 'att-6', linkState: 'confirmed', status: 'notAccepted', decidedBy: 'Trade Approver', decidedAt: '20 Aug 2025 10:05',
        reason: 'The last cargoes include a cargo Emami does not accept. The seller was asked for a substitute by phone.', fields: build('q88', [
          ['vesselName', 'MT Elbe Hamburg', 97], ['imo', '9512384', 98], ['emailImo', '9512384', 95], ['flag', 'Liberia', 96], ['built', '2011', 96], ['dwt', '50,200', 94],
          ['capacityCbm', '53,800', 95], ['capacityMt', '', 0], ['classSociety', 'ABS', 96], ['piClub', 'UK P and I', 95], ['piExpiry', '27 Feb 2026', 94],
          ['hmInsurer', 'Hull underwriters, London', 89], ['hmExpiry', '15 Mar 2026', 90], ['demurrage', '', 0], ['dischargePort', 'Haldia', 96], ['contractRef', 'MOS-25-CPO-1180', 93], ['eta', '05 Sep 2025', 92]], true) },
      { id: 'nom-5', receivedAt: '22 Aug 2025 11:20', q88Doc: null, linkState: 'auto', status: 'pending', fields: noQ88('MT Istria Tiger', '9719627', 'MOS-25-CPO-1180', 'Haldia', '08 Sep 2025') },
    ],
    events: [
      { id: 'ev-11', t: '19 Aug 2025 13:15', from: 'shipping@meranti.example', what: 'Vessel nomination: MT Elbe Hamburg for 5,000 MT CPO to Haldia', kind: 'nomination', mailId: 'eml-15' },
      { id: 'ev-12', t: '22 Aug 2025 11:20', from: 'shipping@meranti.example', what: 'Substitute vessel nomination: MT Istria Tiger for 5,000 MT CPO to Haldia', kind: 'nomination', mailId: 'eml-16' },
    ],
  },
  'T-229': {
    docs: [doc('att-22', 'trade_confirmation', 'SI25-GSD-EAL-SEP-229.pdf', 'pdf', '19 Aug 2025 15:20', null)],
    tc: tcPlain('SI25-GSD-EAL-SEP-229', 'Green Seed Trading DMCC', 'Crude Sunflower Oil', 'sfo', 'Ukraine', '3,000 MT', 'USD 1,120.00 per MT', '01 Sep 2025', '30 Sep 2025', 'Kandla', 'LC, usance 90 days'),
    contract: [],
    nominations: [{ id: 'nom-6', receivedAt: '21 Aug 2025 14:00', q88Doc: null, linkState: 'auto', status: 'pending', fields: noQ88('MT Star Polaris', '9412366', 'SI25-GSD-EAL-SEP-229', 'Kandla', '12 Sep 2025') }],
    events: [{ id: 'ev-13', t: '21 Aug 2025 14:00', from: 'shipping@greenseed.example', what: 'Vessel nomination: MT Star Polaris, 3,000 MT Crude Sunflower Oil loaded with another cargo', kind: 'nomination', mailId: 'eml-14' }],
  },
};

/** The nature of a difference the system cannot work out from numbers, by "trade:field". */
export const natures: Record<string, string> = {
  'T-208:Commodity': 'The TC uses the short name. The contract writes the product in full.',
  'T-208:Origin': 'The contract allows any South American origin. The TC says Argentina. The contract is wider.',
  'T-208:Payment terms': 'The contract states the LC in more detail than the TC.',
  'T-214:Quality': 'The contract names the same standard in more words.',
  'T-214:Origin': 'The contract allows Indonesia as well. The contract is wider.',
  'T-214:Payment terms': 'The usance differs: 120 days in the TC, 90 days in the contract.',
};

/** The contract read from an email that a user links by hand (eml-17, Green Seed). */
export const mailContracts: Record<string, TcField[]> = {
  'eml-17': contractPlain('GS-SFO-2291', 'Green Seed Trading DMCC', 'Crude Sunflower Oil', 'Ukraine or Russia', '3,000 MT', 'USD 1,120.00 per MT', '01 Sep 2025', '30 Sep 2025', 'Kandla', 'Irrevocable LC, usance 90 days', false),
};

/** The vessel update an unlinked email carries; it joins the timeline when a user links the email. */
export const mailEvents: Record<string, Omit<VesselEvent, 'id' | 'mailId'>> = {
  'eml-18': { t: '25 Aug 2025 07:40', from: 'ops@kandlaagency.example', what: 'ETA Kandla 11 Sep 2025 14:00', kind: 'eta' },
  'eml-19': { t: '25 Aug 2025 09:10', from: 'agency@kandlaship.example', what: 'ETA Kandla 04 Oct 2025 08:00', kind: 'eta' },
};

/** What the demo extraction reads from a contract uploaded by hand with no trade (a contract-only trade). */
export const uploadedContract = (fileName: string): TcField[] => build('contract', [
  ['contractNo', fileName.replace(/\.[a-z0-9]+$/i, '').toUpperCase().slice(0, 24), 80], ['beneficiaryName', 'Corvina International', 93], ['beneficiaryAddress', '', 0],
  ['commodity', 'Crude Sunflower Oil', 92], ['quality', 'FOSFA standard', 84], ['origin', 'Russia', 90], ['quantity', '3,000 MT', 95], ['tolerance', '+/- 5% at seller option', 88],
  ['parity', 'CNF Krishnapatnam, India', 91], ['payment', 'Irrevocable LC, usance 120 days', 89], ['price', 'USD 1,118.00 per MT', 93],
  ['loadPort', 'Novorossiysk, Russia', 86], ['dischargePort', 'Krishnapatnam, India', 94], ['shipmentFrom', '01 Oct 2025', 92], ['latestShipment', '31 Oct 2025', 92],
  ['arbitration', 'FOSFA rules, London', 90], ['law', '', 0],
]);
