// Purpose: demo data for step 4: one financing request per contract and vessel, with its bank lines,
// RFQs and bank quotes. The two requests between them show every state the BRD needs:
//   T-208: approved allocation across three banks (the scope sample: 0.45% confirmation, 180 days).
//   T-216: open request: a quote read from the email with values not in the reply and a passed
//          validity date, an RFQ the mailbox could not send, and a scanned quote edited by Treasury
//          whose quantity changed after it was quoted.
// The emails these lines point to are added to the mailbox by area4.ts on first use.
import type { AuditEntry, Financing, Quote } from '../types';

const q = (bank: string, source: Quote['source'], receivedAt: string, v: Partial<Quote>): Quote => ({
  bank, source, mailId: null, receivedAt, fundingCode: null, confPct: null, tenorDays: null, marginPct: null,
  refRate: null, validUntil: null, remarks: null, edits: {}, ...v,
});

export const financing: Record<string, Financing> = {
  'T-208': {
    id: 'FR-208', contractNo: '520/10000001', vessel: 'MT Aurora', createdAt: '16 Dec 2026 18:02',
    banks: ['ubi', 'ib', 'cbi'], alloc: { ubi: 2000, ib: 1500, cbi: 1500 }, status: 'approved',
    preparedBy: 'Treasury Team', submittedAt: '17 Dec 2026 08:50', approvedBy: 'Treasury User', approvedAt: '17 Dec 2026 09:15', returnReason: null,
    rfq: { ubi: 'received', ib: 'received', cbi: 'received' },
    rfqSentAt: { ubi: '16 Dec 2026 18:30', ib: '16 Dec 2026 18:31', cbi: '16 Dec 2026 18:31' }, rfqMail: {},
    quotes: {
      ubi: q('ubi', 'email', '16 Dec 2026 21:05', { fundingCode: 'FC-UBI-2508-031', confPct: 0.45, tenorDays: 180, marginPct: 0.25, refRate: 'SOFR', validUntil: '2026-12-31', remarks: 'Handling charge USD 200 per claim.' }),
      ib: q('ib', 'attachment', '17 Dec 2026 07:48', {
        fundingCode: 'IB/TF/25/0412', confPct: 0.5, tenorDays: 180, marginPct: 0.3, refRate: 'Term-SOFR', validUntil: '2026-12-30', remarks: null,
        edits: { tenorDays: { from: '90', by: 'Treasury Team', at: '17 Dec 2026 08:40' } },
      }),
      cbi: q('cbi', 'scanned', '17 Dec 2026 08:02', { fundingCode: 'CBI-FC-77812', confPct: 0.48, tenorDays: 180, marginPct: 0.28, refRate: 'SOFR', validUntil: '2026-12-29', remarks: 'Minimum confirmation charge USD 350 per LC.' }),
    },
  },
  'T-216': {
    id: 'FR-216', contractNo: 'CIS-25-30188', vessel: 'MT Bow Pioneer', createdAt: '11 Aug 2025 16:20',
    banks: ['citi', 'hdfc', 'axis'], alloc: { citi: 2000, hdfc: 1200, axis: 1000 }, status: 'open', returnReason: null,
    rfq: { citi: 'received', hdfc: 'failed', axis: 'received' },
    rfqSentAt: { citi: '12 Aug 2025 10:05', axis: '12 Aug 2025 10:06' }, rfqMail: {},
    quotes: {
      citi: q('citi', 'email', '12 Aug 2025 17:20', { marginPct: 0.32, refRate: 'Term-SOFR', validUntil: '2025-08-28', remarks: 'Handling charge USD 150 per claim. No prepayment charge.' }),
      hdfc: null,
      axis: q('axis', 'scanned', '13 Aug 2025 11:42', {
        fundingCode: 'AXS/TF/25/7781', confPct: 0.45, tenorDays: 180, marginPct: 0.3, refRate: 'SOFR', validUntil: '2026-12-31', remarks: 'Minimum confirmation charge USD 350 per LC.',
        edits: { confPct: { from: '0.54', by: 'Treasury Team', at: '13 Aug 2025 12:10' } }, qtyChanged: true,
      }),
    },
  },
};

/** Audit lines that belong with the demo requests above. area4.ts places them in time order. */
export const financingAudit: AuditEntry[] = [
  { t: '11 Aug 2025 16:20', who: 'System', what: 'Financing request created for contract CIS-25-30188, vessel MT Bow Pioneer', ref: 'T-216' },
  { t: '12 Aug 2025 09:40', who: 'Treasury Team', what: 'Added Citi India to the allocation', ref: 'T-216' },
  { t: '12 Aug 2025 09:41', who: 'Treasury Team', what: 'Added HDFC Bank to the allocation', ref: 'T-216' },
  { t: '12 Aug 2025 09:41', who: 'Treasury Team', what: 'Added Axis Bank to the allocation', ref: 'T-216' },
  { t: '12 Aug 2025 10:05', who: 'Treasury Team', what: 'RFQ sent to Citi India (tradesvc.in@citi.example)', ref: 'T-216' },
  { t: '12 Aug 2025 10:06', who: 'Treasury Team', what: 'RFQ sent to Axis Bank (trade.fin@axisbank.example)', ref: 'T-216' },
  { t: '12 Aug 2025 10:06', who: 'System', what: 'RFQ to HDFC Bank not sent: the mailbox could not send it', ref: 'T-216' },
  { t: '12 Aug 2025 17:20', who: 'System', what: 'Quote received from Citi India (read from the email)', ref: 'T-216' },
  { t: '13 Aug 2025 11:42', who: 'System', what: 'Quote received from Axis Bank (read from a scanned letter)', ref: 'T-216' },
  { t: '13 Aug 2025 12:10', who: 'Treasury Team', what: 'Edited the Axis Bank quote', ref: 'T-216', field: 'Axis Bank confirmation cost (% per year)', from: '0.54', to: '0.45' },
  { t: '13 Aug 2025 12:15', who: 'Treasury Team', what: 'Changed the allocation for Axis Bank', ref: 'T-216', field: 'Axis Bank allocated quantity (MT)', from: '1200', to: '1000' },
  { t: '16 Dec 2026 18:02', who: 'System', what: 'Financing request created for contract 520/10000001, vessel MT Aurora', ref: 'T-208' },
  { t: '16 Dec 2026 18:30', who: 'Treasury Team', what: 'RFQ sent to Union Bank of India (trade@unionbankofindia.example)', ref: 'T-208' },
  { t: '16 Dec 2026 18:31', who: 'Treasury Team', what: 'RFQ sent to Indian Bank (trade@indianbank.example)', ref: 'T-208' },
  { t: '16 Dec 2026 18:31', who: 'Treasury Team', what: 'RFQ sent to Central Bank of India (trade@centralbank.example)', ref: 'T-208' },
  { t: '16 Dec 2026 21:05', who: 'System', what: 'Quote received from Union Bank of India (read from the email)', ref: 'T-208' },
  { t: '17 Dec 2026 07:48', who: 'System', what: 'Quote received from Indian Bank (read from the attached letter)', ref: 'T-208' },
  { t: '17 Dec 2026 08:02', who: 'System', what: 'Quote received from Central Bank of India (read from a scanned letter)', ref: 'T-208' },
  { t: '17 Dec 2026 08:40', who: 'Treasury Team', what: 'Edited the Indian Bank quote', ref: 'T-208', field: 'Indian Bank tenor (days)', from: '90', to: '180' },
];
