// Purpose: demo LC drafts for step 5. Trade T-208 has three drafts, one per allocated bank, in
// three states: UBI approved (ready to email), IB submitted for approval (waits for a second user)
// and CBI returned for changes (back in draft, with declarations still missing).
// Quantity, amount, funding code and confirmation cost are replaced from the approved allocation
// when the mock store starts; the values here match the demo allocation.
import { amountInWords, buildDocs } from '@/api/rules/lc';
import type { AuditEntry, Declarations, Pack, PackState } from '@/api/types';
import { banks } from './seedMasters';

const PRICE = 1168;
/** Values the preparer typed: the contract leaves partial shipment empty and names no nominated bank. */
const TYPED = { confirmation: 'May add', partialShipment: 'Allowed', nominatedSwift: 'TESTCH15' };

const done: Declarations = { fema: true, ogl: 'Free import under OGL', insuranceValue: 0, policyFileId: 'T-208-policy-2025.pdf', expiry: '30 Oct 2025' };

function pack(bank: string, state: PackState, qty: number, fundingCode: string, confPct: number, extra: Partial<Pack>, decl: Partial<Declarations>): Pack {
  const id = `T-208-${bank}-1`;
  const amount = qty * PRICE;
  const templates = banks.find((b) => b.id === bank)?.templates ?? [];
  return {
    id, bank, state, qty, amount, amountWords: amountInWords(amount), fundingCode, confPct, tenorDays: 180,
    edits: { ...TYPED },
    declarations: { ...done, insuranceValue: Math.round(amount * 1.1), ...decl },
    docs: buildDocs(id, templates, 1), generatedAt: '26 Aug 2025 09:40', preparedBy: 'Trade User',
    returnReason: null, holdReason: null, lcNo: null, issuedOn: null, sentAt: null, sentBy: null, ...extra,
  };
}

export const packs: Record<string, Pack[]> = {
  'T-208': [
    pack('ubi', 'approved', 2000, 'UBI/KOL/TF/25/0814', 0.45,
      { submittedBy: 'Trade User', submittedAt: '26 Aug 2025 09:55', decidedBy: 'Trade Approver', decidedAt: '26 Aug 2025 10:05' }, {}),
    pack('ib', 'submitted', 1500, 'IB-IEP-FC-2508', 0.5,
      { submittedBy: 'Trade User', submittedAt: '26 Aug 2025 10:10', edits: { ...TYPED, loadPort: 'Any port in Argentina' } }, {}),
    pack('cbi', 'draft', 1500, 'CBI/NSR/0825/31', 0.48,
      { submittedBy: 'Trade User', submittedAt: '26 Aug 2025 10:12', decidedBy: 'Trade Approver', decidedAt: '26 Aug 2025 10:20',
        returnReason: 'Please name the load ports from the vessel nomination in 44E and attach the current insurance policy copy.' },
      { ogl: null, insuranceValue: null, policyFileId: null }),
  ],
};

/** Demo vessel and commodity of the seeded drafts, for the LC register rows. */
export const packTrades: Record<string, { supplier: string; commodity: string; vessel: string }> = {
  'T-208': { supplier: 'northfield', commodity: 'CDSBO', vessel: 'MT Aurora' },
};

/** Audit lines of the seeded drafts, newest first. */
export const packAudit: AuditEntry[] = [
  { t: '26 Aug 2025 10:20', who: 'Trade Approver', what: 'Returned the CBI LC draft for changes: Please name the load ports from the vessel nomination in 44E and attach the current insurance policy copy.', ref: 'T-208' },
  { t: '26 Aug 2025 10:12', who: 'Trade User', what: 'Submitted the CBI LC draft for approval', ref: 'T-208' },
  { t: '26 Aug 2025 10:10', who: 'Trade User', what: 'Submitted the IB LC draft for approval', ref: 'T-208' },
  { t: '26 Aug 2025 10:08', who: 'Trade User', what: 'Changed 44E Port of loading on the IB LC draft', ref: 'T-208', field: '44E Port of loading', from: 'San Lorenzo, Argentina', to: 'Any port in Argentina' },
  { t: '26 Aug 2025 10:05', who: 'Trade Approver', what: 'Approved the UBI LC draft for USD 2,336,000', ref: 'T-208' },
  { t: '26 Aug 2025 09:55', who: 'Trade User', what: 'Submitted the UBI LC draft for approval', ref: 'T-208' },
  { t: '26 Aug 2025 09:40', who: 'Trade User', what: 'Created 3 LC drafts: UBI, IB, CBI', ref: 'T-208' },
];
