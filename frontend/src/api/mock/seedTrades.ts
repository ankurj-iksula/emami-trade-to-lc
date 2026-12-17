// Purpose: demo trades, step data, mails and LCs for the mock adapter.
import type { CompareRow, Financing, Lc, Mail, ManualLine, TcField, Trade, VesselEmail } from '../types';

type T = Omit<Trade, 'next' | 'needsMe'>;
export const trades: T[] = [
  { id: 'T-208', tc: 'TC-DEMO-0208', supplier: 'adm', broker: 'Harbour Line Brokers Pte Ltd', brokerEmail: 'ops@harbourline.example', commodity: 'cdsbo', qty: 5000, tol: 2, price: 1174,
    origin: 'Argentina', basis: 'CNF Kandla', shipment: '01 to 31 Aug 2025', payment: '100% LC, usance 180 days', contractNo: '520/10000001', vessel: '9283047', loadPort: 'sanlorenzo', port: 'kandla',
    eta: '06 Sep 2025', received: '14 Aug 2025', owner: 'Trade User', current: 5, status: { 1: 'done', 2: 'done', 3: 'done', 4: 'done', 5: 'active' },
    doneNotes: { 1: 'Confirmed by Trade User, 14 Aug 2025', 2: 'Approved with 1 accepted variance, 16 Aug 2025', 3: 'Approved with 2 conditions, 16 Aug 2025', 4: 'Allocation locked, 19 Aug 2025' } },
  { id: 'T-218', tc: 'EMA-TC-AUG25-218', supplier: 'bunge', broker: 'Bunge Singapore (direct)', brokerEmail: 'broker@bunge-singapore.example', commodity: 'cdsbo', qty: 6000, tol: 2, price: 1165,
    origin: 'Brazil', basis: 'CNF Kandla', shipment: '01 to 30 Sep 2025', payment: '100% LC at sight', port: 'kandla', received: '20 Aug 2025', owner: 'Trade User', current: 1, status: { 1: 'active' }, emamiIssued: true, doneNotes: {} },
  { id: 'T-211', tc: 'EMA-TC-AUG25-211', supplier: 'golden', broker: 'Harbour Line Brokers Pte Ltd', brokerEmail: 'ops@harbourline.example', commodity: 'cpo', qty: 4000, tol: 2, price: 985,
    origin: 'Indonesia', basis: 'CNF Kandla', shipment: 'Aug 2025', payment: '100% LC at sight', port: 'kandla', received: '18 Aug 2025', owner: 'Trade User', current: 1, status: { 1: 'waiting' }, emamiIssued: true,
    waiting: 'Waiting for the broker to counter-sign the Emami-issued trade confirmation (sent 18 Aug 2025).', doneNotes: {} },
  { id: 'T-214', tc: 'EMA-TC-AUG25-214', supplier: 'avere', broker: 'Avere Commodities SA (direct)', brokerEmail: 'trades@avere-commodities.example', commodity: 'rbdpl', qty: 3500, tol: 2, price: 1020,
    origin: 'Malaysia', basis: 'CNF Haldia', shipment: '15 Sep to 15 Oct 2025', payment: '100% LC, usance 120 days', contractNo: 'AVC-25-0914', port: 'haldia', received: '19 Aug 2025', owner: 'Trade User', current: 2,
    status: { 1: 'done', 2: 'active' }, doneNotes: { 1: 'Counter-signed by Avere, confirmed 19 Aug 2025' } },
  { id: 'T-441', tc: 'No TC (contract only)', supplier: 'bunge', broker: 'Bunge Singapore (direct)', brokerEmail: 'broker@bunge-singapore.example', commodity: 'cpo', qty: 6000, tol: 2, price: 985,
    origin: 'Indonesia', basis: 'CNF Kandla', shipment: '01 to 31 Aug 2025', payment: 'Irrevocable LC at sight, 100%', contractNo: 'BCS-25-IDN-CPO-441', port: 'kandla', received: '18 Aug 2025', owner: 'Trade Approver', current: 2,
    status: { 1: 'skipped', 2: 'active' }, manual: true, doneNotes: { 1: 'No trade confirmation. The contract was uploaded by hand.' } },
  { id: 'T-223', tc: 'SI25-VIT-EAL-AUG-223', supplier: 'viterra', broker: 'Harbour Line Brokers Pte Ltd', brokerEmail: 'ops@harbourline.example', commodity: 'cdsbo', qty: 4000, tol: 2, price: 1170,
    origin: 'Argentina', basis: 'CNF Kandla', shipment: '01 to 30 Sep 2025', payment: '100% LC, usance 180 days', contractNo: 'VIT-SC-77120', vessel: '9412366', loadPort: 'rosario', port: 'kandla', eta: '04 Oct 2025', received: '12 Aug 2025', owner: 'Trade Approver', current: 3,
    status: { 1: 'done', 2: 'done', 3: 'active' }, doneNotes: { 1: 'Confirmed 12 Aug 2025', 2: 'Approved, all fields matched, 13 Aug 2025' } },
  { id: 'T-216', tc: 'SI25-CAR-EAL-AUG-216', supplier: 'cargill', broker: 'Harbour Line Brokers Pte Ltd', brokerEmail: 'ops@harbourline.example', commodity: 'cdsbo', qty: 4200, tol: 2, price: 1176,
    origin: 'Brazil', basis: 'CNF Kandla', shipment: '01 to 31 Aug 2025', payment: '100% LC, usance 180 days', contractNo: 'CIS-25-30188', vessel: '9612503', loadPort: 'paranagua', port: 'kandla', eta: '10 Sep 2025', received: '08 Aug 2025', owner: 'Treasury Team', current: 4,
    status: { 1: 'done', 2: 'done', 3: 'done', 4: 'active' }, doneNotes: { 1: 'Confirmed 08 Aug 2025', 2: 'Approved, all fields matched, 09 Aug 2025', 3: 'Approved, all checks passed, 11 Aug 2025' } },
];

const f = (group: string, key: string, value: string, confidence: number, raw?: string): TcField =>
  ({ group, key, value, original: value, confidence, raw, edited: false, checked: confidence >= 90 });
export const tcFields: Record<string, TcField[]> = {
  'T-208': [f('Reference', 'Contract no', 'TC-DEMO-0208', 98), f('Reference', 'Trade date', '14 Aug 2025', 99), f('Parties', 'Seller', 'Northfield Commodities SA', 97),
    f('Parties', 'Seller address', '1 Test Street, 1200 Geneva, Switzerland', 95), f('Parties', 'Buyer', 'Emami Agrotech Ltd', 99), f('Parties', 'Broker', 'Harbour Line Brokers Pte Ltd', 96),
    f('Commercial', 'Commodity', 'Crude Degummed Soybean Oil, edible grade, bulk', 96), f('Commercial', 'Quantity', '5,000 MT (+/- 2% seller option)', 98), f('Commercial', 'Origin', 'Argentina', 87, 'Argentine Origin'),
    f('Commercial', 'Basis', 'CNF Kandla', 95), f('Commercial', 'Price', 'USD 1,174.00 per MT', 98), f('Commercial', 'Payment', '100% LC term', 97), f('Commercial', 'Shipment', '01 Aug to 31 Aug 2025', 96),
    f('Commercial', 'Commission', 'USD 1 per MT (seller account)', 78), f('Commercial', 'Quality', 'FOSFA 54', 94)],
  'T-218': [f('Reference', 'Contract no', 'EMA-TC-AUG25-218', 97), f('Reference', 'Trade date', '20 Aug 2025', 99), f('Parties', 'Seller', 'Bunge Singapore Pte Ltd', 96),
    f('Parties', 'Seller address', '1 Temasek Avenue, Singapore', 84), f('Parties', 'Buyer', 'Emami Agrotech Ltd', 99), f('Parties', 'Broker', 'Direct (no broker)', 92),
    f('Commercial', 'Commodity', 'Crude Degummed Soybean Oil, edible grade, bulk', 95), f('Commercial', 'Quantity', '6,000 MT (+/- 2% seller option)', 97), f('Commercial', 'Origin', 'Brazil', 93),
    f('Commercial', 'Basis', 'CNF Kandla', 95), f('Commercial', 'Price', 'USD 1,165.00 per MT', 71, 'USD 1,165 / 1,156 PMT (amended by hand)'), f('Commercial', 'Payment', '100% LC at sight', 94),
    f('Commercial', 'Shipment', '01 Sep to 30 Sep 2025', 96), f('Commercial', 'Commission', 'None', 88), f('Commercial', 'Quality', 'FOSFA 51 cl.2', 93)],
};

const r = (field: string, tc: string, contract: string, kind: CompareRow['kind'], decision?: CompareRow['decision']): CompareRow => ({ field, tc, contract, kind, decision });
export const compare: Record<string, CompareRow[]> = {
  'T-208': [r('Contract no', 'TC-DEMO-0208', '520/10000001', 'info'), r('Date', '14 Aug 2025', '14 Aug 2025', 'match'), r('Seller', 'Northfield Commodities SA', 'Northfield Commodities SA', 'match'),
    r('Buyer', 'Emami Agrotech Ltd', 'Emami Agrotech Ltd (Emami Tower, 687 Anandapur)', 'match'), r('Commodity', 'Crude Degummed Soybean Oil, edible grade', 'Crude Degummed Soybean Oil, edible grade, fit for human consumption after refining', 'match'),
    r('Quantity', '5,000 MT', '5,000.000 metric tonnes', 'match'), r('Tolerance', '+/- 2% (seller option)', '2% more or less at seller option', 'match'), r('Price', 'USD 1,174.00 per MT', 'USD 1,174.00 per metric ton (plus VAT if applicable)', 'match'),
    r('Basis', 'CNF Kandla', 'CNF 1 safe port, 1 safe berth Kandla, India', 'match'), r('Origin', 'Argentina (Argentine origin)', 'Any origin except one country', 'var', 'accepted'),
    r('Shipment', '01 to 31 Aug 2025', '01 Aug 2025 to 31 Aug 2025', 'match'), r('Payment', '100% LC term', 'Letter of credit, usance 180 days from B/L', 'match'),
    r('Quality', 'FOSFA 54', 'FOSFA 51 cl.2 plus FOSFA 54 extension clause', 'info'), r('Insurance', 'Not stated', 'To be covered by buyer', 'new'), r('Arbitration', 'Not stated', 'FOSFA London, English law', 'new')],
  'T-214': [r('Contract no', 'EMA-TC-AUG25-214', 'AVC-25-0914', 'info'), r('Date', '19 Aug 2025', '19 Aug 2025', 'match'), r('Seller', 'Avere Commodities SA', 'Avere Commodities SA (Kernel group)', 'match'),
    r('Buyer', 'Emami Agrotech Ltd', 'Emami Agrotech Ltd', 'match'), r('Commodity', 'RBD Palm Olein, IV 56 min', 'RBD Palm Olein, IV 56 min, in bulk', 'match'),
    r('Quantity', '3,500 MT', '3,500 metric tonnes', 'match'), r('Tolerance', '+/- 2% (seller option)', '5% more or less at seller option', 'var'), r('Price', 'USD 1,020.00 per MT', 'USD 1,020.00 per metric ton', 'match'),
    r('Basis', 'CNF Haldia', 'CNF 1 safe port Haldia, India', 'match'), r('Origin', 'Malaysia', 'Malaysia and/or Indonesia', 'var'),
    r('Shipment', '15 Sep to 15 Oct 2025', '15 Sep 2025 to 15 Oct 2025', 'match'), r('Payment', '100% LC, usance 120 days', 'Irrevocable LC, usance 90 days from B/L', 'var'),
    r('Quality', 'PORAM', 'PORAM standard specification', 'match'), r('Insurance', 'Not stated', 'To be covered by buyer', 'new'), r('Arbitration', 'Not stated', 'PORAM rules, Kuala Lumpur', 'new')],
  'T-223': [r('Seller', 'Viterra BV', 'Viterra BV', 'match'), r('Quantity', '4,000 MT', '4,000 metric tonnes', 'match'), r('Price', 'USD 1,170.00 per MT', 'USD 1,170.00 per metric ton', 'match'), r('Payment', '100% LC, usance 180 days', 'LC usance 180 days from B/L', 'match')],
  'T-216': [r('Seller', 'Cargill International SA', 'Cargill International SA', 'match'), r('Quantity', '4,200 MT', '4,200 metric tonnes', 'match'), r('Price', 'USD 1,176.00 per MT', 'USD 1,176.00 per metric ton', 'match'), r('Payment', '100% LC, usance 180 days', 'LC usance 180 days from B/L', 'match')],
};
export const varNotes: Record<string, string> = {
  'T-208 Origin': 'The contract allows any origin except one country. Argentina is inside that, so the risk is low. The LC description of goods (field 45A) should follow the contract wording.',
  Origin: 'The contract allows a wider origin than the trade confirmation. The LC description of goods (field 45A) follows the value approved here.',
  Tolerance: 'The contract allows 5% more or less. The trade confirmation says 2%. The LC tolerance (field 39A) follows whichever is approved here.',
  Payment: 'The tenor differs: 120 days in the trade confirmation, 90 days in the contract. This changes the financing cost and the LC drafts (field 42C).',
};

export const manualLines: Record<string, ManualLine[]> = {
  'T-441': ([['Contract no', 'BCS-25-IDN-CPO-441', 96], ['Date', '18 Aug 2025', 98], ['Seller', 'Bunge Singapore Pte Ltd', 95], ['Buyer', 'Emami Agrotech Ltd', 99],
    ['Commodity', 'Crude Palm Oil (CPO), Indonesia origin', 94], ['Quantity', '6,000.000 MT', 97], ['Tolerance', '+/- 2% seller option', 92], ['Price', 'USD 985.00 per MT (amended by hand)', 72],
    ['Basis', 'CNF Kandla, India', 96], ['Incoterm', 'CNF (Incoterms 2020)', 91], ['Shipment', '01 Aug 2025 to 31 Aug 2025', 97], ['Port of loading', 'Belawan, Dumai or Lubuk Gaung (Indonesia)', 90],
    ['Port of discharge', 'Kandla (Deendayal), India', 98], ['Payment', 'Irrevocable LC at sight, 100%', 93], ['Quality', 'PORAM standard: FFA max 5%, M and I max 0.25%', 89], ['Arbitration', 'PORAM rules, Kuala Lumpur', 85]] as [string, string, number][])
    .map(([key, value, confidence]) => ({ key, value, confidence, state: 'pending' as const })),
};

export const quality: [string, string, string][] = [
  ['FFA (as oleic, molecular weight 282)', 'Basis 1.00%, max 1.25%', '1.01 to 1.05%: 0.6% discount. 1.06 to 1.15%: 0.9%. 1.16 to 1.25%: 1.2%.'],
  ['Moisture and volatile matter', 'Max 0.20%', 'None'], ['Impurities (insoluble in petrol ether)', 'Max 0.10%', 'None'],
  ['Lecithin (as phosphorus)', 'Basis 0.02%, max 0.025%', '0.021 to 0.025%: sliding discount 0.2 to 1.2%'],
  ['Unsaponifiable matter', 'Max 1.50%', 'None'], ['Colour (Lovibond 1 inch cell)', 'Not darker than 50 yellow and 5 red', 'None'], ['Minimum flashpoint', '250 F (121 C)', 'None'],
];
export const terms: [string, string][] = [
  ['Failure to pay', '9% per year interest from the payment due date. The seller may terminate.'], ['Discharge rate', '100 MT per running hour, NOR WIBON / WIPON / WIFPON / WICCON'],
  ['Force majeure', 'War, flood, fire, storm, lockout, government acts. The seller may extend or cancel.'], ['Arbitration', 'FOSFA rules of arbitration and appeal, London (English law)'],
  ['Sanctions', 'US, EU, UK, Swiss and UN sanctions compliance required'], ['ISPS Code', 'Buyer warrants Kandla port is ISPS Code compliant'],
  ['Title and risk', 'Risk passes at the vessel rail at the load port. Title passes on payment.'], ['Anti-corruption', 'US FCPA and OECD Convention compliance'],
];

export const vesselEmails: Record<string, VesselEmail[]> = {
  'T-208': [
    { t: '15 Aug 2025 09:12', from: 'operations@adm.example', what: 'Vessel nomination: MT Aurora for 5,000 MT CDSBO to Kandla', kind: 'Nomination' },
    { t: '15 Aug 2025 11:40', from: 'chartering@tankerops.example', what: 'Q88 for MT Aurora (IMO 9283047)', kind: 'Q88' },
    { t: '22 Aug 2025 16:05', from: 'operations@adm.example', what: 'ETD San Lorenzo 23 Aug, ETA Kandla 06 Sep', kind: 'ETA / ETD update' },
    { t: '03 Sep 2025 10:20', from: 'agency@kandlaship.example', what: 'Lightering arranged at Kandla outer anchorage, 1,400 MT', kind: 'Discharge update' },
    { t: '07 Sep 2025 18:45', from: 'agency@kandlaship.example', what: 'Discharge completed: 4,986.420 MT', kind: 'Discharge update' }],
  'T-223': [
    { t: '20 Aug 2025 08:30', from: 'execution@viterra.example', what: 'Vessel nomination: MT Stena Polaris for 4,000 MT CDSBO to Kandla', kind: 'Nomination' },
    { t: '20 Aug 2025 12:02', from: 'chartering@stenabulk.example', what: 'Q88 for MT Stena Polaris (IMO 9412366)', kind: 'Q88' }],
};

const sbi = { ref: 'AUG25/39', by: 'SBI London', rate: '6M SOFR + 25 bps', allIn: 5.42, handling: 'USD 200 per claim', prepay: 'USD 2,000', valid: '02 Sep 2025' };
export const financing: Record<string, Financing> = {
  'T-208': { banks: ['ubi', 'ib', 'cbi'], alloc: { ubi: 2000, ib: 1500, cbi: 1500 }, tenor: '180 days BL', locked: true, rfq: { ubi: 'received', ib: 'received', cbi: 'received' }, sentAt: '19 Aug 2025 11:16',
    quotes: { ubi: sbi, ib: sbi, cbi: sbi }, confirm: { bank: 'zkb', rate: '0.50% per year, min USD 350', discount: '1M SOFR + 50 bps for 14 days', role: 'Confirm and negotiate' } },
  'T-216': { banks: ['citi', 'hdfc'], alloc: { citi: 2500, hdfc: 1500 }, tenor: '180 days BL', locked: false, rfq: { citi: 'received', hdfc: 'sent' },
    quotes: { citi: { ref: 'CITI-TF-8812', by: 'Citi London', rate: '6M SOFR + 32 bps', allIn: 5.49, handling: 'USD 150 per claim', prepay: 'None', valid: '28 Aug 2025' }, hdfc: null } },
};
