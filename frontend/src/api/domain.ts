// Purpose: pure business rules shared by every area (step names, quantity band, next action
// text). Vessel checks are in rules/vessel.ts and LC fields in rules/lc.ts. The backend owns the real rules; the test data uses these, and the
// screens use the small display helpers. No side effects.
import type { Access, Area, MailType, StepNo, Trade } from './types';

export const STEP_NAMES: Record<StepNo | 6, string> = {
  1: 'Trade confirmation', 2: 'Sales contract', 3: 'Vessel and compliance', 4: 'Financing', 5: 'LC application', 6: 'Timeline',
};

export const NEXT_ACTION: Record<StepNo, string> = {
  1: 'Review the extracted trade confirmation',
  2: 'Reconcile the sales contract',
  3: 'Decide on the nominated vessel',
  4: 'Link the LC lines and give the finance go-ahead',
  5: 'Make the LC documents and give them to the bank',
};

/** Quantity times price; 0 while either is not read, so a total counts only known values. */
export const tradeValue = (t: Pick<Trade, 'qty' | 'price'>) => (t.qty ?? 0) * (t.price ?? 0);

/** Allowed quantity band for a trade: contract quantity plus or minus tolerance. */
export function qtyBand(t: Pick<Trade, 'qty' | 'tol'>) {
  const qty = t.qty ?? 0, tol = t.tol ?? 0;
  return { lo: Math.round(qty * (1 - tol / 100)), hi: Math.round(qty * (1 + tol / 100)) };
}

export const OUT_OF_SYSTEM: Record<StepNo, string> = {
  1: 'validation on the broker side, automated messaging to external parties',
  2: 'contract negotiation, contract drafting',
  3: 'live vessel tracking (AIS), port authority integration',
  4: 'direct bank API for live quotes, FX hedging, live SOFR rate feed',
  5: 'SWIFT messaging, digital signatures, submission through a bank API',
};

/**
 * The contract terms kept as separate fields (Q-S2-F03-1). Step 2 shows them on the contract terms
 * card (TradeDetail.contractFields uses these keys) and step 5 fills the LC draft from them.
 * Every other clause stays as clause text.
 */
export const CONTRACT_KEYS = {
  contractNo: 'Contract number', commodity: 'Commodity', quality: 'Quality', origin: 'Origin',
  quantity: 'Quantity', tolerance: 'Tolerance', price: 'Price', parity: 'Parity (price basis)', payment: 'Payment terms',
  beneficiaryName: 'Beneficiary name', beneficiaryAddress: 'Beneficiary address',
  loadPort: 'Load port', dischargePort: 'Discharge port', shipmentFrom: 'Shipment from', latestShipment: 'Latest shipment date',
  extensionClause: 'Shipment extension clause', partialShipment: 'Partial shipment', transhipment: 'Transhipment',
  lcForm: 'LC form', advisingBank: 'Advising or confirming bank', expiryRule: 'LC expiry rule', expiryPlace: 'Place of expiry',
  lcAmountTolerance: 'LC amount and tolerance', arbitration: 'Arbitration', law: 'Governing law',
} as const;
export type ContractKey = keyof typeof CONTRACT_KEYS;

/** The master row a trade refers to: by id, or by name when a document's text was not linked to an id. */
export const byRef = <T extends { id: string; name: string }>(list: T[], ref: string | null | undefined): T | undefined =>
  list.find((x) => x.id === ref) ?? (ref ? list.find((x) => x.name.toLowerCase() === ref.trim().toLowerCase()) : undefined);

/** Who may link or re-type an email: mailbox editors, and the team that works on the email's step
 *  (Treasury and Finance for a funding quote). */
const MAIL_AREA: Partial<Record<MailType, Area>> = { plan: 'lc_plan', tc: 'trade', sc: 'trade', vn: 'vessel', q88: 'vessel', vu: 'vessel', quote: 'financing', lc: 'lc' };
export const mayChangeMail = (type: MailType, access: Partial<Record<Area, Access>> | undefined) =>
  access?.mailbox === 'edit' || access?.[MAIL_AREA[type] ?? 'mailbox'] === 'edit';
