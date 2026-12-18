// Purpose: the field keys and screen labels of the three reviewed documents of steps 1 to 3: the
// trade confirmation (TC), the sales contract and the vessel nomination with its Q88. The API sends
// each extracted field with its key; the screens and the audit lines show the label.
// Scope: BRD S1-F01 to S1-F08, S1-M02 (Q-S1-M02-1), S2-W05, S2-F01 to S2-F05 (Q-S2-F03-1), S3-D01, S3-A02.
// No side effects.
import { CONTRACT_KEYS, type ContractKey } from '../domain';
import type { FieldDoc } from '../types';

/** TC fields in screen order. Shipment window is captured as two dates (S1-F05). */
export const TC_KEYS = {
  tcNumber: 'TC number (contract reference)', tradeDate: 'Trade date',
  seller: 'Seller', buyer: 'Buyer', broker: 'Broker',
  commodity: 'Commodity (as written)', commodityMaster: 'Commodity in the master',
  quantity: 'Quantity', tolerance: 'Tolerance', price: 'Price',
  shipmentFrom: 'Shipment from', shipmentTo: 'Shipment to',
  payment: 'Payment terms', origin: 'Origin', destination: 'Destination port', quality: 'Quality',
} as const;
export type TcKey = keyof typeof TC_KEYS;

/**
 * The seven scope fields a trade cannot be confirmed without (Q-S1-M02-1). The shipment window counts
 * as one field with two dates. The commodity must also be matched to the commodity master (Q-S1-F02-1).
 */
export const TC_REQUIRED: (TcKey | 'shipmentWindow')[] = ['tcNumber', 'commodity', 'quantity', 'price', 'shipmentFrom', 'shipmentTo', 'shipmentWindow', 'payment', 'origin'];

/** The group each contract term is shown in on the contract terms card (S2-W05). */
export const CONTRACT_GROUPS: Record<ContractKey, 'Trade' | 'Logistics' | 'Finance' | 'Legal' | 'Quantity'> = {
  contractNo: 'Trade', commodity: 'Trade', quality: 'Trade', origin: 'Trade', beneficiaryName: 'Trade', beneficiaryAddress: 'Trade',
  quantity: 'Quantity', tolerance: 'Quantity',
  loadPort: 'Logistics', dischargePort: 'Logistics', parity: 'Logistics', shipmentFrom: 'Logistics', latestShipment: 'Logistics',
  extensionClause: 'Logistics', partialShipment: 'Logistics', transhipment: 'Logistics',
  price: 'Finance', payment: 'Finance', lcForm: 'Finance', advisingBank: 'Finance', expiryRule: 'Finance', expiryPlace: 'Finance', lcAmountTolerance: 'Finance',
  arbitration: 'Legal', law: 'Legal',
};
export const CONTRACT_GROUP_ORDER = ['Trade', 'Quantity', 'Logistics', 'Finance', 'Legal'] as const;

/** Contract clauses kept as clause text only (Q-S2-F03-1). Their keys start with "clause.". */
export const CONTRACT_CLAUSES: Record<string, string> = {
  'clause.lcDeadline': 'LC opening deadline', 'clause.insurance': 'Insurance', 'clause.discharge': 'Discharge rate and demurrage',
  'clause.charges': 'Bank charges', 'clause.documents': 'Shipping documents', 'clause.conditions': 'Additional conditions',
  'clause.presentation': 'Period for presentation', 'clause.instructions': 'Instructions to the paying bank',
};

/** Vessel nomination and Q88 fields in screen order (S3-D01, S3-A02). */
export const Q88_KEYS = {
  vesselName: 'Vessel name', imo: 'IMO number', emailImo: 'IMO number in the nomination email', flag: 'Flag', built: 'Year built',
  dwt: 'Deadweight (MT)', capacityCbm: 'Cargo capacity (cubic metres or MT)', capacityMt: 'Cargo capacity (MT)',
  classSociety: 'Class society', piClub: 'P and I club', piExpiry: 'P and I cover expiry',
  hmInsurer: 'Hull and machinery insurer', hmExpiry: 'Hull and machinery cover expiry',
  demurrage: 'Demurrage rate (USD per day)', dischargePort: 'Discharge port', portMaster: 'Discharge port in the master', contractRef: 'Contract reference in the nomination', eta: 'Vessel ETA',
} as const;
export type Q88Key = keyof typeof Q88_KEYS;

/** What a user types when the Q88 does not state a value. Every vessel field needs a value and a check. */
export const NOT_GIVEN = 'Not given';

/** Fields the server reads in addition to the ones the screens list by name. */
const LIVE_ONLY: Partial<Record<FieldDoc, Record<string, string>>> = {
  tc: { sellerAddress: 'Seller address', shipmentWindow: 'Shipment period', commission: 'Commission' },
  q88: { lastDrydock: 'Last dry dock', lastSire: 'Last SIRE inspection' },
};

/** The screen label of a field key of one reviewed document. Unknown keys show as they are. */
export function fieldLabel(doc: FieldDoc, key: string): string {
  const map: Record<string, string> = doc === 'tc' ? TC_KEYS : doc === 'q88' ? Q88_KEYS : { ...CONTRACT_KEYS, ...CONTRACT_CLAUSES, commodityMaster: TC_KEYS.commodityMaster };
  return map[key] ?? LIVE_ONLY[doc]?.[key] ?? key;
}

/**
 * The TC and contract comparison of Step 2: six terms. Each row pairs a TC key with contract keys;
 * the shipment period is one joined row (Shipment from and Latest shipment date).
 */
export const COMPARE_TERMS: { field: string; tc: TcKey[]; contract: ContractKey[] }[] = [
  { field: 'Quantity', tc: ['quantity'], contract: ['quantity'] },
  { field: 'Price', tc: ['price'], contract: ['price'] },
  { field: 'Shipment period', tc: ['shipmentFrom', 'shipmentTo'], contract: ['shipmentFrom', 'latestShipment'] },
  { field: 'Payment terms', tc: ['payment'], contract: ['payment'] },
  { field: 'Quality', tc: ['quality'], contract: ['quality'] },
  { field: 'Origin', tc: ['origin'], contract: ['origin'] },
];
