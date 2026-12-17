// Purpose: the data shapes the screens read and write. The Django REST API returns these
// same shapes (see API_CONTRACT.md); the mock adapter builds them from demo data.
// Scope: types only, no logic.

export type Id = string;
export type StepNo = 1 | 2 | 3 | 4 | 5;
export type StepState = 'active' | 'done' | 'waiting' | 'skipped';
export type Tone = 'ok' | 'warn' | 'bad' | 'info' | 'neutral';

export interface Me { name: string; role: string; title: string; initials: string; isAdmin: boolean }
export interface Thresholds { high: number; medium: number }
export interface MailboxSettings { address: string; lastSync: string; connected: boolean; emailsThisWeek: number; thresholds: Thresholds }

export interface Supplier {
  id: Id; name: string; short: string; country: string; banks: Id[]; lcType: string;
  trades: number; status: 'Active' | 'Draft'; clauses: string[];
}
export interface Bank {
  id: Id; name: string; short: string; swift: string; branch: string; email: string;
  role: 'Issuing' | 'Reimbursing' | 'Confirming'; docs: number;
  form: 'Ready' | 'Blank form awaited' | 'Not started' | 'Not needed';
  limitM: number; usedM: number;
}
export interface Commodity { id: Id; code: string; hs: string; name: string; origins: string; spec: string }
export interface Port { id: Id; name: string; country: string; type: 'Load' | 'Discharge'; draft: number; isps: boolean }
export interface Vessel {
  imo: string; name: string; flag: string; built: number; dwt: number; tankCbm: number; draft: number;
  cls: string; inClass: boolean; pi: string; piIG: boolean; coating: string; isps: boolean; sanctions: string;
  last3: string[]; cleanLast3: boolean; owner: string; priorNames: string; drydock: string; piCover: string;
  sire: string; tradesWithEmami: number; pump: string; loa: string; heating: string;
  extra: [string, string][];
}
export interface Rule { id: Id; name: string; on: boolean; limit?: number; max?: number; crit: string }
export interface User { id: Id; name: string; email: string; role: string; title: string; last: string; active: boolean }
export type Access = 'edit' | 'view' | 'none';
export interface RoleMatrix { roles: string[]; areas: { area: string; access: Access[] }[] }
export interface Template { id: Id; name: string; used: string; subject: string; body: string }
export interface AuditEntry { t: string; who: string; what: string; ref: string }

export interface TcField { group: string; key: string; value: string; original: string; confidence: number; raw?: string; edited: boolean; checked: boolean }
export type VarDecision = 'accepted' | 'flagged' | 'amend';
export interface CompareRow { field: string; tc: string; contract: string; kind: 'match' | 'var' | 'new' | 'info'; decision?: VarDecision; note?: string; why?: string }
export interface ManualLine { key: string; value: string; confidence: number; state: 'pending' | 'approved' | 'edited' | 'rejected' }
export interface VesselEmail { t: string; from: string; what: string; kind: string }
export interface CheckResult { id: Id; name: string; crit: string; actual: string; result: 'pass' | 'warn' | 'fail'; note: string }

export interface Quote { ref: string; by: string; rate: string; allIn: number; handling: string; prepay: string; valid: string }
export interface Financing {
  banks: Id[]; alloc: Record<Id, number>; tenor: string; locked: boolean;
  rfq: Record<Id, 'received' | 'sent' | 'none'>; sentAt?: string;
  quotes: Record<Id, Quote | null>;
  confirm?: { bank: Id; rate: string; discount: string; role: string };
}
export type PackState = 'draft' | 'generated' | 'sent' | 'issued';
export interface Pack { bank: Id; state: PackState; edits: Record<number, string>; generatedAt?: string; lcNo?: string }
export type SourceTag = 'sc' | 'cfg' | 'calc' | 'mst' | 'fin';
export interface SwiftField { label: string; tag: string; value: string; source: SourceTag; edited?: boolean }

export interface Trade {
  id: Id; tc: string; supplier: Id; broker: string; brokerEmail: string; commodity: Id;
  qty: number; tol: number; price: number; origin: string; basis: string; shipment: string; payment: string;
  contractNo?: string; vessel?: string; loadPort?: Id; port: Id; eta?: string; received: string;
  owner: string; current: StepNo; status: Partial<Record<StepNo, StepState>>;
  doneNotes: Partial<Record<StepNo, string>>; emamiIssued?: boolean; waiting?: string; manual?: boolean;
  next: string; needsMe: boolean;
}
export interface TradeDetail extends Trade {
  tcFields: TcField[]; compare: CompareRow[]; manualLines: ManualLine[];
  checks: CheckResult[]; accepted: Record<Id, boolean>; vesselEmails: VesselEmail[]; newQ88Item?: [string, string];
  financing?: Financing; packs: Pack[]; log: AuditEntry[];
}

export type MailType = 'tc' | 'sc' | 'vn' | 'q88' | 'quote' | 'lc';
export interface Mail {
  id: Id; box: 'in' | 'out'; from: string; name: string; subject: string; type: MailType; confidence: number;
  time: string; trade?: Id; step?: StepNo; state: 'new' | 'done' | 'waiting'; unread: boolean; kind?: string;
  body: string; file?: string; size?: string; scanned?: boolean;
}
export type LcStatus = 'Draft' | 'Issued' | 'Accepted' | 'Matured' | 'Paid';
export interface Lc { no: string; issued: string; bank: Id; supplier: Id; commodity: string; qty: number; amount: number; tenor: string; maturity: string; maturityDays: number; status: LcStatus; trade?: Id }
export interface Report { id: string; name: string; covers: string }

export interface Masters {
  suppliers: Supplier[]; banks: Bank[]; commodities: Commodity[]; ports: Port[]; vessels: Vessel[];
}
export interface EmailDraft { to: string; cc: string; subject: string; body: string; attachments: string[] }
