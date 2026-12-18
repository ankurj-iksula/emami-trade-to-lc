// Purpose: test rows of the LC register: three LCs issued for earlier trades, before the LC plan existed.
// area5.ts adds one row for each LC application and keeps it in step after each change.
import type { Lc } from '@/api/types';

const issued = (trade: string, bank: string, supplier: string, commodity: string, qty: number, price: number, no: string, on: string, vessel: string, fundingCode: string, confPct: number): Lc =>
  ({ id: `${trade}-${bank}-1`, no, issued: on, bank, supplier, commodity, qty, amount: qty * price, tenorDays: 180, status: 'Issued', line: null, name: null, givenOn: null, trade, tc: '', vessel, fundingCode, confPct });

export const lcs: Lc[] = [
  issued('T-171', 'ubi', 'northfield', 'CDSBO', 3000, 1150, 'UBI/LC/25/00231', '24 Jun 2025', 'MT Istria Tiger', 'UBI/KOL/TF/25/0611', 0.45),
  issued('T-184', 'icici', 'verdania', 'CDSBO', 4000, 1165, 'ICI/ILC/25/07731', '18 Jul 2025', 'MT Star Polaris', 'ICICI-TF-0718-22', 0.52),
  issued('T-192', 'axis', 'meranti', 'CPO', 5000, 1012, 'AXS-ILC-25-0921', '05 Aug 2025', 'MT Elbe Hamburg', 'AXIS/TF/2508/119', 0.47),
];
