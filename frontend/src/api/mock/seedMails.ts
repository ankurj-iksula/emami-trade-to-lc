// Purpose: demo mailbox items and LC register rows for the mock adapter.
import type { Lc, Mail } from '../types';

export const mails: Mail[] = [
  { id: 'm1', box: 'in', from: 'ops@harbourline.example', name: 'Harbour Line Brokers', subject: 'CONFIRMATION OF TRADE - TC-DEMO-0208 - 5,000 MT CDSBO', type: 'tc', confidence: 96, time: '14 Aug, 15:42', trade: 'T-208', step: 1, state: 'done', unread: false,
    body: 'Dear Emami Team,\n\nWe are pleased to confirm the trade done on 14 August 2025 between Northfield Commodities SA (seller) and Emami Agrotech Ltd (buyer) for 5,000 MT (+/- 2%) Crude Degummed Soybean Oil of edible grade in bulk, Argentine origin, at USD 1,174.00 PMT CNF Kandla.\n\nShipment: 01 to 31 August 2025\nPayment: 100% LC term\nFOSFA 54\n\nBest regards,\nHarbour Line Brokers Pte Ltd', file: 'TC-DEMO-0208.pdf', size: '142 KB, 1 page', scanned: false },
  { id: 'm2', box: 'in', from: 'broker@bunge-singapore.example', name: 'Bunge Singapore', subject: 'RE: TRADE CERT EMA-TC-AUG25-218 - 6,000 MT CDSBO Brazil - counter-signed', type: 'tc', confidence: 94, time: 'Today, 10:12', trade: 'T-218', step: 1, state: 'new', unread: true,
    body: 'Dear Trade,\n\nPlease find our counter-signed copy of your trade certificate EMA-TC-AUG25-218. Note the price amendment by hand on page 1.\n\nRegards,\nBunge Singapore Pte Ltd', file: 'EMA-TC-AUG25-218_signed.pdf', size: '1.2 MB, 2 pages, scanned image', scanned: true },
  { id: 'm3', box: 'in', from: 'contracts@avere-commodities.example', name: 'Avere Commodities', subject: 'Sales Contract AVC-25-0914 - RBD Palm Olein 3,500 MT', type: 'sc', confidence: 95, time: 'Today, 09:41', trade: 'T-214', step: 2, state: 'new', unread: true,
    body: 'Dear Sirs,\n\nPlease find attached the sales contract AVC-25-0914 for your signature.\n\nKind regards,\nContracts desk, Avere Commodities SA', file: 'AVC-25-0914.pdf', size: '388 KB, 9 pages', scanned: false },
  { id: 'm4', box: 'in', from: 'execution@viterra.example', name: 'Viterra', subject: 'NEW VESSEL - MT STENA POLARIS - 4,000 MT CDSBO to Kandla', type: 'vn', confidence: 92, time: 'Today, 08:30', trade: 'T-223', step: 3, state: 'new', unread: true,
    body: 'Dear Emami Team,\n\nWe nominate MT Stena Polaris (IMO 9412366) to lift 4,000 MT CDSBO from Rosario, ETA load port 12 Sep 2025.\n\nQ88 to follow from the owners.\n\nViterra execution' },
  { id: 'm5', box: 'in', from: 'chartering@stenabulk.example', name: 'Stena Bulk', subject: 'Q88 - MT Stena Polaris (IMO 9412366)', type: 'q88', confidence: 89, time: 'Today, 12:02', trade: 'T-223', step: 3, state: 'new', unread: true,
    body: 'Please find the Q88 attached.\n\nStena Bulk chartering', file: 'Q88_Stena_Polaris.pdf', size: '610 KB, 6 pages', scanned: false },
  { id: 'm6', box: 'in', from: 'tradeops.london@citi.example', name: 'Citi London', subject: 'Quote CITI-TF-8812 - Supplier credit RFQ - USD 2.94M (Cargill / Citi India)', type: 'quote', confidence: 95, time: 'Yesterday, 17:20', trade: 'T-216', step: 4, state: 'new', unread: true,
    body: 'Dear Treasury team,\n\nOur indicative terms: 6M SOFR + 32 bps, handling USD 150 per claim, no prepayment charge. Valid until 28 Aug 2025.\n\nCiti London, Trade Finance' },
  { id: 'm7', box: 'in', from: 'trade@unionbankofindia.co.example', name: 'Union Bank of India', subject: 'LC issuance confirmation - UBIDEMO2500231 - ADM / UBI', type: 'lc', confidence: 97, time: '15 Mar, 11:02', state: 'done', unread: false,
    body: 'We confirm issuance of LC UBIDEMO2500231 for USD 5,870,000 in favour of Northfield Commodities SA.\n\nUnion Bank of India, Industrial Finance Branch', file: 'LC_UBIDEMO2500231.pdf', size: '96 KB, 3 pages', scanned: false },
  { id: 'o1', box: 'out', from: 'ops@harbourline.example', name: 'To: Harbour Line Brokers', subject: 'DRAFT TRADE CERTIFICATE - EMA-TC-AUG25-211 - 4,000 MT CPO Indonesia - for validation', type: 'tc', confidence: 97, time: '18 Aug, 11:24', trade: 'T-211', step: 1, state: 'waiting', unread: false, kind: 'Emami-issued trade certificate',
    body: 'Dear Harbour Line Team,\n\nWe have not received your formal trade confirmation. Please find attached our trade certificate EMA-TC-AUG25-211 for the agreed trade of 4,000 MT (+/- 2%) Crude Palm Oil, Indonesian origin, at USD 985.00 PMT CNF Kandla, shipment August 2025.\n\nKindly validate, counter-sign and return so that we can proceed with the LC.\n\nBest regards,\nTrade User, AVP Trade, Emami Agrotech Ltd', file: 'EMA-TC-AUG25-211_CPO_Harbour Line.pdf', size: '98 KB, 1 page', scanned: false },
  { id: 'o2', box: 'out', from: 'trades@avere-commodities.example', name: 'To: Avere Commodities', subject: 'DRAFT TRADE CERTIFICATE - EMA-TC-AUG25-214 - 3,500 MT RBDPL Malaysia - please counter-sign', type: 'tc', confidence: 95, time: '17 Aug, 16:02', trade: 'T-214', step: 1, state: 'done', unread: false, kind: 'Emami-issued trade certificate',
    body: 'Dear Avere Team,\n\nPlease counter-sign the attached trade certificate EMA-TC-AUG25-214.\n\nRegards,\nTrade User', file: 'EMA-TC-AUG25-214.pdf', size: '96 KB, 1 page', scanned: false },
  { id: 'o3', box: 'out', from: 'trade@unionbankofindia.co.example', name: 'To: Union Bank of India', subject: 'RFQ: T-208 - USD 2,348,000 - CDSBO', type: 'quote', confidence: 100, time: '19 Aug, 11:16', trade: 'T-208', step: 4, state: 'done', unread: false, kind: 'RFQ sent by the system',
    body: 'RFQ sent from the trade mailbox using the RFQ to bank template.' },
];

const l = (no: string, issued: string, bank: string, supplier: string, commodity: string, qty: number, amount: number, tenor: string, maturity: string, maturityDays: number, status: Lc['status']): Lc =>
  ({ no, issued, bank, supplier, commodity, qty, amount, tenor, maturity, maturityDays, status });
export const lcs: Lc[] = [
  l('UBIDEMO2500231', '15 Mar 2025', 'ubi', 'adm', 'CDSBO', 5000, 5870000, '180 days BL', '12 Sep 2025', -96, 'Issued'),
  l('0124225FLU000156', '22 Jan 2025', 'idfc', 'greenseed', 'SFO', 3150, 3698520, '90 days BL', '12 Jun 2026', 6, 'Accepted'),
  l('16325', '12 Feb 2025', 'ubi', 'adm', 'CDSBO', 5000, 5870000, '90 days BL', '06 Feb 2026', -120, 'Matured'),
  l('8425', '15 Apr 2025', 'ubi', 'mewah', 'CPO', 5750, 6678681, '180 days BL', '15 Aug 2026', 70, 'Issued'),
  l('FBLC25/0721', '22 Mar 2025', 'cbi', 'viterra', 'CDSBO', 7235, 8500000, '180 days BL', '22 Sep 2026', 108, 'Issued'),
  l('UBI-2025-301', '10 May 2025', 'ubi', 'cargill', 'CDSBO', 4200, 4940400, '180 days BL', '10 Nov 2026', 157, 'Paid'),
  l('IB-IFC-0042', '02 Apr 2025', 'ib', 'viterra', 'CDSBO', 1895, 2222784, '180 days BL', '28 Jul 2026', 52, 'Issued'),
];
