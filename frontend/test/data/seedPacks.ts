// Purpose: test data of step 5: the LC applications of trade T-208, one for each LC line, in four states.
// LC-01 is with the bank, LC-02 is approved (ready to give to the bank), LC-03 waits for the second person and
// LC-04 was returned for changes. Every other linked LC line starts with an empty application.
import { buildDocs } from '@/api/rules/lc';
import type { AuditEntry, Declarations, Pack } from '@/api/types';
import { banks } from './seedMasters';

/** What the store keeps of an application. The rest is worked out from the LC line and the trade. */
export type SeedPack = Pick<Pack, 'state' | 'edits' | 'declarations' | 'docs'> & Partial<Pick<Pack, 'generatedAt' | 'preparedBy' | 'submittedBy' | 'submittedAt' | 'decidedBy' | 'decidedAt' | 'returnReason' | 'givenBy' | 'lcNo' | 'issuedOn' | 'sentAt' | 'sentBy' | 'sendFailure'>>;

/** Values the preparer typed: the contract leaves partial shipment empty and names no nominated bank. */
const TYPED = { confirmation: 'May add', partialShipment: 'Allowed', nominatedSwift: 'TESTCH15' };
const done: Declarations = { fema: true, femaValues: {}, ogl: 'Free import under OGL', insuranceValue: 1900000, policyFileId: 'T-208-policy-2025.pdf', expiry: '30 Oct 2025' };
const docs = (line: string, bank: string) => buildDocs(`lc-${line}`, banks.find((b) => b.id === bank)?.templates ?? [], 1);

export const packs: Record<string, SeedPack> = {
  101: { state: 'given', edits: { ...TYPED }, declarations: { ...done }, docs: docs('101', 'hdfc'), generatedAt: '26 Aug 2025 09:20', preparedBy: 'Trade User', submittedBy: 'Trade User', submittedAt: '26 Aug 2025 09:25', decidedBy: 'Trade Approver', decidedAt: '26 Aug 2025 09:50', givenBy: 'Trade User' },
  102: { state: 'approved', edits: { ...TYPED }, declarations: { ...done }, docs: docs('102', 'ubi'), generatedAt: '26 Aug 2025 09:40', preparedBy: 'Trade User', submittedBy: 'Trade User', submittedAt: '26 Aug 2025 09:55', decidedBy: 'Trade Approver', decidedAt: '26 Aug 2025 10:05' },
  103: { state: 'submitted', edits: { ...TYPED, loadPort: 'Any port in Argentina' }, declarations: { ...done }, docs: docs('103', 'ib'), generatedAt: '26 Aug 2025 10:00', preparedBy: 'Trade User', submittedBy: 'Trade User', submittedAt: '26 Aug 2025 10:10' },
  104: { state: 'draft', edits: { ...TYPED }, declarations: { ...done, ogl: null, insuranceValue: null, policyFileId: null }, docs: [], generatedAt: null, preparedBy: 'Trade User', submittedBy: 'Trade User', submittedAt: '26 Aug 2025 10:12', decidedBy: 'Trade Approver', decidedAt: '26 Aug 2025 10:20',
    returnReason: 'Please name the load ports from the vessel nomination in 44E and attach the current insurance policy copy.' },
};

/** Audit lines of these applications, newest first. */
export const packAudit: AuditEntry[] = [
  { t: '26 Aug 2025 10:30', who: 'Trade User', what: 'Gave the LC application of LC-01 to HDFC Bank on 26 Aug 2025', ref: 'T-208' },
  { t: '26 Aug 2025 10:20', who: 'Trade Approver', what: 'Returned the LC documents of LC-04 for changes: Please name the load ports from the vessel nomination in 44E and attach the current insurance policy copy.', ref: 'T-208' },
  { t: '26 Aug 2025 10:12', who: 'Trade User', what: 'Submitted the LC documents of LC-04 for approval', ref: 'T-208' },
  { t: '26 Aug 2025 10:10', who: 'Trade User', what: 'Submitted the LC documents of LC-03 for approval', ref: 'T-208' },
  { t: '26 Aug 2025 10:08', who: 'Trade User', what: 'Changed 44E Port of loading on LC-03', ref: 'T-208', field: '44E Port of loading', from: 'San Lorenzo, Argentina', to: 'Any port in Argentina' },
  { t: '26 Aug 2025 10:05', who: 'Trade Approver', what: 'Approved the LC documents of LC-02', ref: 'T-208' },
  { t: '26 Aug 2025 09:55', who: 'Trade User', what: 'Submitted the LC documents of LC-02 for approval', ref: 'T-208' },
  { t: '26 Aug 2025 09:50', who: 'Trade Approver', what: 'Approved the LC documents of LC-01', ref: 'T-208' },
  { t: '26 Aug 2025 09:25', who: 'Trade User', what: 'Submitted the LC documents of LC-01 for approval', ref: 'T-208' },
];
