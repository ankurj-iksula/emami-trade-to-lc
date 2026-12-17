// Purpose: pure business rules the screens show (vessel checks, allocation band, LC fields,
// next action text). The backend owns the real rules; the mock adapter uses these, and the
// screens use the small display helpers. No side effects.
import type { Bank, CheckResult, Commodity, Financing, Port, Rule, StepNo, SwiftField, Supplier, Trade, Vessel } from './types';

export const STEP_NAMES: Record<StepNo | 6, string> = {
  1: 'Trade confirmation', 2: 'Sales contract', 3: 'Vessel and compliance', 4: 'Financing', 5: 'LC application', 6: 'Timeline',
};

export const NEXT_ACTION: Record<StepNo, string> = {
  1: 'Review the extracted trade confirmation',
  2: 'Reconcile the sales contract',
  3: 'Decide on the nominated vessel',
  4: 'Approve the bank allocation',
  5: 'Generate and send the LC packs',
};

export const tradeValue = (t: Pick<Trade, 'qty' | 'price'>) => t.qty * t.price;

/** Allowed quantity band for a trade: contract quantity plus or minus tolerance. */
export function qtyBand(t: Pick<Trade, 'qty' | 'tol'>) {
  return { lo: Math.round(t.qty * (1 - t.tol / 100)), hi: Math.round(t.qty * (1 + t.tol / 100)) };
}

/** Runs every active admin rule against a vessel; returns one result per rule. */
export function vesselChecks(t: Trade, v: Vessel, discharge: Port, rules: Rule[], year = 2025): CheckResult[] {
  const age = year - v.built;
  const need = Math.ceil(t.qty * (1 + t.tol / 100));
  const pass = (ok: boolean): CheckResult['result'] => (ok ? 'pass' : 'fail');
  const eval1: Record<string, () => Pick<CheckResult, 'actual' | 'result' | 'note'>> = {
    age: () => {
      const r = rules.find((x) => x.id === 'age')!;
      const res = age >= (r.max ?? 99) ? 'fail' : age >= (r.limit ?? 99) ? 'warn' : 'pass';
      return { actual: `${age} years (built ${v.built})`, result: res, note: res === 'warn' ? 'War risk charges apply.' : res === 'fail' ? `Over ${r.max} years.` : '' };
    },
    class: () => ({ actual: `${v.cls}${v.inClass ? ', in class' : ', out of class'}`, result: pass(v.inClass), note: '' }),
    cargo: () => ({ actual: v.last3.join(', '), result: pass(v.cleanLast3), note: '' }),
    capacity: () => ({ actual: `${v.dwt.toLocaleString('en-US')} DWT for ${need.toLocaleString('en-US')} MT`, result: pass(v.dwt >= need), note: '' }),
    pi: () => ({ actual: v.pi + (v.piIG ? ' (International Group)' : ''), result: pass(v.piIG), note: '' }),
    coating: () => ({ actual: v.coating, result: pass(/epoxy|stainless/i.test(v.coating)), note: '' }),
    isps: () => ({ actual: v.isps ? 'Certificate valid' : 'Not valid', result: pass(v.isps), note: '' }),
    sanctions: () => ({ actual: v.sanctions, result: pass(v.sanctions === 'Clear'), note: '' }),
    draft: () => {
      const over = v.draft > discharge.draft;
      return { actual: `${v.draft} m against ${discharge.draft} m at ${discharge.name}`, result: over ? 'warn' : 'pass', note: over ? 'Lightering must be arranged.' : '' };
    },
  };
  return rules.filter((r) => r.on && eval1[r.id]).map((r) => ({
    id: r.id, name: r.name,
    crit: r.crit.replace(/\{limit\}/g, String(r.limit)).replace(/\{max\}/g, String(r.max)),
    ...eval1[r.id](),
  }));
}

export interface SwiftCtx { t: Trade; bank: Bank; fin: Financing; supplier: Supplier; port: Port; commodity: Commodity; confirmBank?: Bank }

/** Builds the MT 700 field list for one bank's LC. Each value carries its source tag. */
export function swiftFields({ t, bank, fin, supplier, port, commodity, confirmBank }: SwiftCtx): SwiftField[] {
  const q = fin.quotes[bank.id];
  const qty = fin.alloc[bank.id] ?? 0;
  const amt = qty * t.price;
  const c = fin.confirm;
  const F = (label: string, tag: string, value: string, source: SwiftField['source']): SwiftField => ({ label, tag, value, source });
  return [
    F('Contract number', '', `${t.contractNo ?? ''} dated ${t.received}`, 'sc'),
    F('Form of LC', '40A', 'Irrevocable', 'cfg'),
    F('Date and place of expiry', '31D', '30/09/2025, Switzerland', 'calc'),
    F('Applicant', '50', 'Emami Agrotech Ltd, 687 Anandapur EM Bypass, Kolkata 700 107', 'mst'),
    F('Beneficiary', '59', `${supplier.name}, ${supplier.country}`, 'sc'),
    F('Currency and amount', '32B', `USD ${amt.toLocaleString('en-US')}.00`, 'calc'),
    F('Tolerance', '39A', `Plus or minus ${t.tol} percent`, 'sc'),
    F('Additional amounts covered', '39C', q ? `${q.rate} per year from funding to maturity${c ? '; confirmation ' + c.rate : ''}` : 'Pending bank quote', 'fin'),
    F('Available with / by', '41D', confirmBank ? `${confirmBank.name} (${confirmBank.swift}), by negotiation` : 'Any bank, by negotiation', 'fin'),
    F('Drafts at', '42C', `${fin.tenor.replace('BL', 'from date of shipment')}`, 'fin'),
    F('Drawee', '42A', `${bank.name} (${bank.swift})`, 'cfg'),
    F('Partial shipments', '43P', 'Not allowed', 'cfg'),
    F('Transhipment', '43T', 'Not allowed', 'cfg'),
    F('Port of loading', '44E', `Any port in ${commodity.origins}`, 'sc'),
    F('Port of discharge', '44F', `${port.name}, ${port.country}`, 'sc'),
    F('Latest shipment date', '44C', t.shipment, 'sc'),
    F('Description of goods', '45A', `${qty.toLocaleString('en-US')} MT ${commodity.name} in bulk, CFR ${port.name}, ${port.country}. Origin: ${t.origin}.`, 'sc'),
    F('Documents required', '46A', `Commercial invoice in triplicate; full set clean on board B/L to order of ${bank.name}; certificate of origin; surveyor certificate; weight and quality certificate; tank cleanliness certificate; beneficiary certificate`, 'sc'),
    F('Reimbursing bank', '53D', q?.by === 'SBI London' ? 'State Bank of India, London (SBINGB2L)' : 'Not applicable', 'fin'),
  ];
}

export const PACK_DOCS: [string, string][] = [
  ['LC application form', 'Bank form layout, SWIFT MT 700 fields'],
  ['FEMA declaration cum undertaking', 'Section 10(5), FEMA 1999'],
  ['OGL declaration', 'Import under Open General Licence, HS code from the commodity master'],
  ['Marine insurance declaration', 'Open cover policy from the insurance master'],
  ['Annexure I (SWIFT format)', 'Additional conditions, quality and reimbursement instructions'],
  ['LC undertaking (interest for late payment)', 'Undertaking if funds from the reimbursing bank arrive late'],
  ['Covering letter', 'To the branch, with the account to debit'],
  ['Stamp paper annexures', 'Non-judicial stamp papers as the bank requires'],
];

export const OUT_OF_SYSTEM: Record<StepNo, string> = {
  1: 'validation on the broker side, automated messaging to external parties',
  2: 'contract negotiation, contract drafting',
  3: 'live vessel tracking (AIS), port authority integration',
  4: 'direct bank API for live quotes, FX hedging, live SOFR rate feed',
  5: 'SWIFT messaging, digital signatures, submission through a bank API',
};
