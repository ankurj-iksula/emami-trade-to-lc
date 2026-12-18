// Purpose: the demo trade list for the mock adapter. Step data lives in seed123.ts (steps 1 to 3),
// seedFinancing.ts (step 4) and seedPacks.ts (step 5). Together the trades show every state of
// steps 1 to 3: T-208 is the BRD sample, the others each carry one exception path.
// vessel holds the IMO number of the approved vessel.
import type { Trade } from '@/api/types';

type T = Omit<Trade, 'next' | 'needsMe'>;
export const trades: T[] = [
  // The BRD sample: confirmed TC, contract approved with three accepted differences, MT Aurora approved.
  { id: 'T-208', contractStatus: 'confirmed', receivedAt: '13 Aug 2025 09:12', confirmedBy: 'Trade User', confirmedAt: '13 Aug 2025 11:40', tc: 'NF/TC/0208/25', supplier: 'northfield', broker: 'Harbour Line Brokers Pte Ltd', brokerEmail: 'ops@harbourline.example', commodity: 'cdsbo', qty: 5000, tol: 2, price: 1168,
    origin: 'Argentine origin', basis: 'CNF Kandla', shipment: '01 Aug 2025 to 31 Aug 2025', payment: 'Irrevocable, confirmed LC at sight', contractNo: '520/10000001', vessel: '9100009', loadPort: 'sanlorenzo', port: 'kandla',
    eta: '06 Sep 2025', received: '13 Aug 2025', owner: 'Trade User', current: 5, status: { 1: 'done', 2: 'done', 3: 'done', 4: 'done', 5: 'active' },
    doneNotes: { 1: 'Confirmed by Trade User, 13 Aug 2025', 2: 'Approved with 3 accepted differences, 18 Aug 2025', 3: 'MT Aurora approved by Trade Approver with 5 lines accepted with a reason, 25 Aug 2025', 4: 'Allocation approved by Treasury User, 26 Aug 2025' } },
  // Scanned TC read with OCR: the email body differs from the PDF and the payment terms are not found.
  { id: 'T-218', contractStatus: 'awaited', receivedAt: '20 Aug 2025 08:47', tc: 'EMA-TC-AUG25-218', supplier: 'bayline', broker: 'Bayline Singapore (direct)', brokerEmail: 'broker@bayline-singapore.example', commodity: 'cdsbo', qty: 6000, tol: 2, price: 1165,
    origin: 'Brazil', basis: 'CNF Kandla', shipment: '01 Sep 2025 to 30 Sep 2025', payment: '', port: 'kandla', received: '20 Aug 2025', owner: 'Trade User', current: 1, status: { 1: 'active' }, doneNotes: {} },
  // The TC could not be read at all: the user types the terms by hand.
  { id: 'T-211', contractStatus: 'awaited', receivedAt: '18 Aug 2025 16:05', tc: 'Not found in the TC', supplier: 'golden', broker: 'Harbour Line Brokers Pte Ltd', brokerEmail: 'ops@harbourline.example', commodity: 'cpo', qty: null, tol: null, price: null,
    origin: '', basis: '', shipment: '', payment: '', port: 'kandla', received: '18 Aug 2025', owner: 'Trade User', current: 1, status: { 1: 'active' }, doneNotes: {} },
  // Contract received with four differences to decide; a revised TC is waiting.
  { id: 'T-214', contractStatus: 'received', receivedAt: '19 Aug 2025 10:20', confirmedBy: 'Trade User', confirmedAt: '19 Aug 2025 15:02', tc: 'EMA-TC-AUG25-214', supplier: 'averna', broker: 'Averna Commodities SA (direct)', brokerEmail: 'trades@averna-commodities.example', commodity: 'rbdpl', qty: 3500, tol: 2, price: 1020,
    origin: 'Malaysia', basis: 'CNF Haldia', shipment: '15 Sep 2025 to 15 Oct 2025', payment: 'LC, usance 120 days', contractNo: 'AVC-25-0914', port: 'haldia', received: '19 Aug 2025', owner: 'Trade User', current: 2,
    status: { 1: 'done', 2: 'active' }, doneNotes: { 1: 'Confirmed by Trade User, 19 Aug 2025' } },
  // A TC was confirmed; the seller's contract has not arrived. A vessel was nominated early (co-loading).
  { id: 'T-229', contractStatus: 'awaited', receivedAt: '19 Aug 2025 15:20', confirmedBy: 'Trade User', confirmedAt: '19 Aug 2025 17:45', tc: 'SI25-GSD-EAL-SEP-229', supplier: 'greenseed', broker: 'Harbour Line Brokers Pte Ltd', brokerEmail: 'ops@harbourline.example', commodity: 'sfo', qty: 3000, tol: 2, price: 1120,
    origin: 'Ukraine', basis: 'CNF Kandla', shipment: '01 Sep 2025 to 30 Sep 2025', payment: 'LC, usance 90 days', port: 'kandla', received: '19 Aug 2025', owner: 'Trade User', current: 2,
    status: { 1: 'done', 2: 'active' }, doneNotes: { 1: 'Confirmed by Trade User, 19 Aug 2025' } },
  // Contract uploaded by hand with no TC: each line is reviewed on its own.
  { id: 'T-441', contractStatus: 'received', receivedAt: '18 Aug 2025 12:31', tc: 'No TC (contract only)', supplier: 'bayline', broker: 'Bayline Singapore (direct)', brokerEmail: 'broker@bayline-singapore.example', commodity: 'cpo', qty: 6000, tol: 2, price: 985,
    origin: 'Indonesia', basis: 'CNF Kandla', shipment: '01 Aug 2025 to 31 Aug 2025', payment: 'Irrevocable LC at sight, 100%', contractNo: 'BCS-25-IDN-CPO-441', port: 'kandla', received: '18 Aug 2025', owner: 'Trade Approver', current: 2,
    status: { 1: 'skipped', 2: 'active' }, manual: true, doneNotes: { 1: 'No trade confirmation. The contract was uploaded by hand.' } },
  // Vessel under review: Q88 checklist with lines to check by hand; a revised contract is waiting.
  { id: 'T-223', contractStatus: 'confirmed', receivedAt: '12 Aug 2025 09:55', confirmedBy: 'Trade User', confirmedAt: '12 Aug 2025 13:10', tc: 'SI25-VER-EAL-AUG-223', supplier: 'verdania', broker: 'Harbour Line Brokers Pte Ltd', brokerEmail: 'ops@harbourline.example', commodity: 'cdsbo', qty: 4000, tol: 2, price: 1170,
    origin: 'Argentina', basis: 'CNF Kandla', shipment: '01 Sep 2025 to 30 Sep 2025', payment: 'LC, usance 180 days', contractNo: 'VER-SC-77120', loadPort: 'rosario', port: 'kandla', eta: '04 Oct 2025', received: '12 Aug 2025', owner: 'Trade Approver', current: 3,
    status: { 1: 'done', 2: 'done', 3: 'active' }, doneNotes: { 1: 'Confirmed by Trade User, 12 Aug 2025', 2: 'Approved, all terms matched, 13 Aug 2025' } },
  // First vessel not accepted; the substitute was nominated without a Q88.
  { id: 'T-226', contractStatus: 'confirmed', receivedAt: '11 Aug 2025 10:40', confirmedBy: 'Trade User', confirmedAt: '11 Aug 2025 12:05', tc: 'SI25-MER-EAL-AUG-226', supplier: 'meranti', broker: 'Harbour Line Brokers Pte Ltd', brokerEmail: 'ops@harbourline.example', commodity: 'cpo', qty: 5000, tol: 2, price: 990,
    origin: 'Malaysia', basis: 'CNF Haldia', shipment: '01 Sep 2025 to 30 Sep 2025', payment: 'LC at sight', contractNo: 'MOS-25-CPO-1180', port: 'haldia', received: '11 Aug 2025', owner: 'Trade Approver', current: 3,
    status: { 1: 'done', 2: 'done', 3: 'active' }, doneNotes: { 1: 'Confirmed by Trade User, 11 Aug 2025', 2: 'Approved, all terms matched, 12 Aug 2025' } },
  // Vessel approved; financing is with Treasury. A port change waits for a user.
  { id: 'T-216', contractStatus: 'confirmed', receivedAt: '08 Aug 2025 11:03', confirmedBy: 'Trade User', confirmedAt: '08 Aug 2025 14:48', tc: 'SI25-CAR-EAL-AUG-216', supplier: 'carrow', broker: 'Harbour Line Brokers Pte Ltd', brokerEmail: 'ops@harbourline.example', commodity: 'cdsbo', qty: 4200, tol: 2, price: 1176,
    origin: 'Brazil', basis: 'CNF Kandla', shipment: '01 Aug 2025 to 31 Aug 2025', payment: 'LC, usance 180 days', contractNo: 'CIS-25-30188', vessel: '9612503', loadPort: 'paranagua', port: 'kandla', eta: '10 Sep 2025', received: '08 Aug 2025', owner: 'Treasury Team', current: 4,
    status: { 1: 'done', 2: 'done', 3: 'done', 4: 'active' }, doneNotes: { 1: 'Confirmed by Trade User, 08 Aug 2025', 2: 'Approved, all terms matched, 09 Aug 2025', 3: 'MT Blue Pioneer approved with 3 lines accepted with a reason, 11 Aug 2025' } },
];
