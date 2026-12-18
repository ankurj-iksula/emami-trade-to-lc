// Purpose: demo data for step 4: one financing request per contract and vessel, with its bank lines,
// RFQs and bank quotes. The two requests between them show every state the BRD needs:
//   T-208: approved allocation across three banks (the scope sample: 0.45% confirmation, 180 days).
//   T-216: open request: a quote read from the email with values not in the reply and a passed
//          validity date, an RFQ the mailbox could not send, and a scanned quote edited by Treasury
//          whose quantity changed after it was quoted. Its earlier request, for the vessel that was
//          substituted, is closed and kept read only (Q-S4-M04-1).
// The emails these lines point to are added to the mailbox by area4.ts on first use.
import type { AuditEntry, Financing, Quote } from '@/api/types';

const q = (bank: string, source: Quote['source'], receivedAt: string, v: Partial<Quote>): Quote => ({
  bank, source, mailId: null, receivedAt, fundingCode: null, confPct: null, tenorDays: null, marginPct: null,
  refRate: null, validUntil: null, remarks: null, edits: {}, ...v,
});

export const financing: Record<string, Financing> = {
  'T-208': {
    id: 'FR-208', contractNo: '520/10000001', vessel: 'MT Aurora', createdAt: '25 Aug 2025 18:02',
    banks: ['ubi', 'ib', 'cbi'], alloc: { ubi: 2000, ib: 1500, cbi: 1500 }, status: 'approved',
    preparedBy: 'Treasury Team', submittedAt: '26 Aug 2025 08:50', approvedBy: 'Treasury User', approvedAt: '26 Aug 2025 09:15', returnReason: null,
    rfq: { ubi: 'received', ib: 'received', cbi: 'received' },
    rfqSentAt: { ubi: '25 Aug 2025 18:30', ib: '25 Aug 2025 18:31', cbi: '25 Aug 2025 18:31' }, rfqMail: {},
    quotes: {
      ubi: q('ubi', 'email', '25 Aug 2025 21:05', { fundingCode: 'FC-UBI-2508-031', confPct: 0.45, tenorDays: 180, marginPct: 0.25, refRate: 'SOFR', validUntil: '2025-09-09', remarks: 'Handling charge USD 200 per claim.' }),
      ib: q('ib', 'attachment', '26 Aug 2025 07:48', {
        fundingCode: 'IB/TF/25/0412', confPct: 0.5, tenorDays: 180, marginPct: 0.3, refRate: 'Term-SOFR', validUntil: '2025-09-08', remarks: null,
        edits: { tenorDays: { from: '90', by: 'Treasury Team', at: '26 Aug 2025 08:40' } },
      }),
      cbi: q('cbi', 'scanned', '26 Aug 2025 08:02', { fundingCode: 'CBI-FC-77812', confPct: 0.48, tenorDays: 180, marginPct: 0.28, refRate: 'SOFR', validUntil: '2025-09-07', remarks: 'Minimum confirmation charge USD 350 per LC.' }),
    },
  },
  'T-216': {
    id: 'FR-216-2', contractNo: 'CIS-25-30188', vessel: 'MT Blue Pioneer', createdAt: '11 Aug 2025 12:30',
    banks: ['citi', 'hdfc', 'axis'], alloc: { citi: 2000, hdfc: 1200, axis: 1000 }, status: 'open', returnReason: null,
    rfq: { citi: 'received', hdfc: 'failed', axis: 'received' },
    rfqSentAt: { citi: '12 Aug 2025 10:05', axis: '12 Aug 2025 10:06' }, rfqMail: {},
    quotes: {
      citi: q('citi', 'email', '12 Aug 2025 17:20', { marginPct: 0.32, refRate: 'Term-SOFR', validUntil: '2025-08-22', remarks: 'Handling charge USD 150 per claim. No prepayment charge.' }),
      hdfc: null,
      axis: q('axis', 'scanned', '13 Aug 2025 11:42', {
        fundingCode: 'AXS/TF/25/7781', confPct: 0.45, tenorDays: 180, marginPct: 0.3, refRate: 'SOFR', validUntil: '2025-09-09', remarks: 'Minimum confirmation charge USD 350 per LC.',
        edits: { confPct: { from: '0.54', by: 'Treasury Team', at: '13 Aug 2025 12:10' } }, qtyChanged: true,
      }),
    },
  },
};

/** Earlier requests that were closed, newest first, for each trade (Q-S4-M04-1). */
export const closedFinancing: Record<string, Financing[]> = {
  'T-216': [{
    id: 'FR-216', contractNo: 'CIS-25-30188', vessel: 'MT Elbe Hamburg', createdAt: '09 Aug 2025 17:40',
    banks: ['citi', 'hdfc'], alloc: { citi: 2000, hdfc: 2200 }, status: 'closed',
    closedReason: 'Vessel substituted: MT Elbe Hamburg replaced by MT Blue Pioneer', closedAt: '11 Aug 2025 12:30', returnReason: null,
    rfq: { citi: 'sent', hdfc: 'none' }, rfqSentAt: { citi: '10 Aug 2025 09:15' }, rfqMail: {},
    quotes: { citi: null, hdfc: null },
  }],
};

/** Audit lines that belong with the demo requests above. area4.ts places them in time order. */
export const financingAudit: AuditEntry[] = [
  { t: '09 Aug 2025 17:40', who: 'System', what: 'Financing request created for contract CIS-25-30188, vessel MT Elbe Hamburg', ref: 'T-216' },
  { t: '10 Aug 2025 09:10', who: 'Treasury Team', what: 'Added Citi India to the allocation', ref: 'T-216' },
  { t: '10 Aug 2025 09:11', who: 'Treasury Team', what: 'Added HDFC Bank to the allocation', ref: 'T-216' },
  { t: '10 Aug 2025 09:15', who: 'Treasury Team', what: 'RFQ sent to Citi India (tradesvc.in@citi.example)', ref: 'T-216' },
  { t: '11 Aug 2025 12:30', who: 'System', what: 'Financing request closed. Vessel substituted: MT Elbe Hamburg replaced by MT Blue Pioneer', ref: 'T-216' },
  { t: '11 Aug 2025 12:30', who: 'System', what: 'Financing request created for contract CIS-25-30188, vessel MT Blue Pioneer', ref: 'T-216' },
  { t: '12 Aug 2025 09:40', who: 'Treasury Team', what: 'Added Citi India to the allocation', ref: 'T-216' },
  { t: '12 Aug 2025 09:41', who: 'Treasury Team', what: 'Added HDFC Bank to the allocation', ref: 'T-216' },
  { t: '12 Aug 2025 09:41', who: 'Treasury Team', what: 'Added Axis Bank to the allocation', ref: 'T-216' },
  { t: '12 Aug 2025 10:05', who: 'Treasury Team', what: 'RFQ sent to Citi India (tradesvc.in@citi.example)', ref: 'T-216' },
  { t: '12 Aug 2025 10:06', who: 'Treasury Team', what: 'RFQ sent to Axis Bank (trade.fin@axisbank.example)', ref: 'T-216' },
  { t: '12 Aug 2025 10:06', who: 'System', what: 'RFQ to HDFC Bank not sent: the mailbox could not send it', ref: 'T-216' },
  { t: '12 Aug 2025 17:20', who: 'System', what: 'Quote received from Citi India (read from the email)', ref: 'T-216' },
  { t: '13 Aug 2025 11:42', who: 'System', what: 'Quote received from Axis Bank (read from a scanned letter)', ref: 'T-216' },
  { t: '13 Aug 2025 12:10', who: 'Treasury Team', what: 'Edited the Axis Bank quote', ref: 'T-216', field: 'Axis Bank confirmation cost (% per year)', from: '0.54', to: '0.45' },
  { t: '13 Aug 2025 12:15', who: 'Treasury Team', what: 'Changed the allocation for Axis Bank', ref: 'T-216', field: 'Axis Bank allocated quantity (MT)', from: '1,200', to: '1,000' },
  { t: '25 Aug 2025 18:02', who: 'System', what: 'Financing request created for contract 520/10000001, vessel MT Aurora', ref: 'T-208' },
  { t: '25 Aug 2025 18:30', who: 'Treasury Team', what: 'RFQ sent to Union Bank of India (trade@unionbankofindia.example)', ref: 'T-208' },
  { t: '25 Aug 2025 18:31', who: 'Treasury Team', what: 'RFQ sent to Indian Bank (trade@indianbank.example)', ref: 'T-208' },
  { t: '25 Aug 2025 18:31', who: 'Treasury Team', what: 'RFQ sent to Central Bank of India (trade@centralbank.example)', ref: 'T-208' },
  { t: '25 Aug 2025 21:05', who: 'System', what: 'Quote received from Union Bank of India (read from the email)', ref: 'T-208' },
  { t: '26 Aug 2025 07:48', who: 'System', what: 'Quote received from Indian Bank (read from the attached letter)', ref: 'T-208' },
  { t: '26 Aug 2025 08:02', who: 'System', what: 'Quote received from Central Bank of India (read from a scanned letter)', ref: 'T-208' },
  { t: '26 Aug 2025 08:40', who: 'Treasury Team', what: 'Edited the Indian Bank quote', ref: 'T-208', field: 'Indian Bank tenor (days)', from: '90', to: '180' },
];
