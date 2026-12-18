// Purpose: demo LC register rows. Three LCs issued for earlier trades, plus one row for each demo
// LC draft (seedPacks). The mock store keeps the draft rows in step with the drafts after each change.
// LC status has the five Q13 values only; maturity and payment are not in the build (P-M27).
import { lcRow } from '@/api/rules/lc';
import type { Lc } from '@/api/types';
import { packs, packTrades } from './seedPacks';

const issued = (trade: string, bank: string, supplier: string, commodity: string, qty: number, price: number, no: string, on: string, vessel: string, fundingCode: string, confPct: number): Lc =>
  ({ id: `${trade}-${bank}-1`, no, issued: on, bank, supplier, commodity, qty, amount: qty * price, tenorDays: 180, status: 'Issued', trade, vessel, fundingCode, confPct });

export const lcs: Lc[] = [
  issued('T-171', 'ubi', 'northfield', 'CDSBO', 3000, 1150, 'UBI/LC/25/00231', '24 Jun 2025', 'MT Istria Tiger', 'UBI/KOL/TF/25/0611', 0.45),
  issued('T-184', 'icici', 'verdania', 'CDSBO', 4000, 1165, 'ICI/ILC/25/07731', '18 Jul 2025', 'MT Star Polaris', 'ICICI-TF-0718-22', 0.52),
  issued('T-192', 'axis', 'meranti', 'CPO', 5000, 1012, 'AXS-ILC-25-0921', '05 Aug 2025', 'MT Elbe Hamburg', 'AXIS/TF/2508/119', 0.47),
  ...Object.entries(packs).flatMap(([trade, list]) => list.map((p) => lcRow({ id: trade, ...packTrades[trade] }, p)).filter((x): x is Lc => !!x)),
];
