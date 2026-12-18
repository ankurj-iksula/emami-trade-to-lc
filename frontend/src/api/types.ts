// Purpose: the data shapes the screens read and write. The Django REST API returns these
// same shapes (see API_CONTRACT.md).
// Scope: types only, no logic. Every field traces to a BRD row or an open-question default
// (docs/brd, docs/OPEN_QUESTIONS.md). A value the build has no source for is null, and the
// screens show it as "Not recorded" or "Not found", never as a guess.

export type Id = string;
export type StepNo = 1 | 2 | 3 | 4 | 5;
export type StepState = 'active' | 'done' | 'waiting' | 'skipped';
export type Tone = 'ok' | 'warn' | 'bad' | 'info' | 'neutral';

/** Access areas. The server works them out from the role matrix and enforces them (403). */
export type Area = 'mailbox' | 'trade' | 'vessel' | 'financing' | 'lc' | 'mis' | 'admin';
export type Access = 'edit' | 'view' | 'none';
export interface Me {
  id: Id; name: string; role: string; title: string; initials: string; isAdmin: boolean;
  /** What this user may do in each area (Q14). */
  access: Record<Area, Access>;
}
export interface Thresholds { high: number; medium: number }
export interface MailboxSettings { address: string; lastSync: string; connected: boolean; emailsThisWeek: number; thresholds: Thresholds }
/** Admin lists that start empty; empty means "check by hand" (Q8, Q-S5-F18-1). */
export interface Lists { classSocieties: string[]; oglStatuses: string[]; referenceRates: string[] }
/** Company values set by an administrator (D27). mailDomain is a server setting, shown only. */
export interface Company { applicant: string; rfqCc: string; mailDomain: string }

export interface Supplier {
  id: Id; name: string; short: string; country: string; banks: Id[]; lcType: string | null;
  /** For reference only; field 59 of the LC comes from the contract. */
  address?: string;
  trades: number; status: 'Active' | 'Draft';
  /** Standard clauses: 46A documents required and 47A additional conditions together (Q-S5-A05-2). */
  clauses: string[];
  /** MT 700 field 46A, documents required. */
  documents: string[];
  /** MT 700 field 47A, additional conditions. */
  conditions: string[];
}
export type TemplateKind = 'form' | 'annexure' | 'fema' | 'ogl' | 'insurance' | 'undertaking' | 'covering' | 'stamp' | 'other';
/** One Word template in a bank's document set (10 to 12 per bank, P-M04). */
export interface BankTemplate { id: Id; name: string; kind: TemplateKind; fileName: string; updatedAt: string }
export interface BankText { presentation: string; charges: string; instructions: string }
export interface Bank {
  id: Id; name: string; short: string; swift: string; branch: string | null; email: string;
  role: 'Issuing' | 'Reimbursing' | 'Confirming';
  /** The email template used for this bank's RFQ. No RFQ can be sent while it is null (Q-S4-M01-1). */
  rfqTemplateId: Id | null;
  /** The bank's own LC document set. LC creation stops for a bank with none (Q-S5-A04-1). */
  templates: BankTemplate[];
  /** Not in the BRD; kept for the master only. Always shown as information, never a check. */
  limitM: number | null; usedM: number | null;
  /** The bank's own wording for MT 700 fields 48 (presentation period), 71B (charges) and 78 (instructions to the bank). Empty text means not set. */
  bankText: BankText;
}
export interface Commodity { id: Id; code: string; hs: string | null; name: string; origins: string | null; spec: string | null }
export interface Port { id: Id; name: string; country: string; type: 'Load' | 'Discharge' | 'Load and discharge'; draft: number | null; isps: boolean | null }
export interface Vessel {
  imo: string; name: string; flag: string; built: number | null; dwt: number | null; tankCbm: number | null; draft: number | null;
  cls: string | null; inClass: boolean | null; pi: string | null; piIG: boolean | null; coating: string | null; isps: boolean | null; sanctions: string | null;
  last3: string[]; cleanLast3: boolean | null; owner: string | null; priorNames: string | null; drydock: string | null; piCover: string | null;
  sire: string | null; tradesWithEmami: number | null; pump: string | null; loa: string | null; heating: string | null;
  extra: [string, string][];
}
/**
 * A vessel check (Q7): IMO number, capacity, insurance and class are built. Vessel age and demurrage
 * exist as settings whose limit starts empty; an empty limit means "check by hand".
 */
export interface Rule { id: Id; name: string; on: boolean; limit?: number | null; max?: number | null; crit: string }
export interface User { id: Id; name: string; email: string; role: string; title: string; last: string; active: boolean }
export interface RoleMatrix { roles: string[]; areas: { area: string; key: Area; access: Access[] }[] }
export interface Template { id: Id; name: string; used: string; subject: string; body: string }
/** One audit line. A field edit carries the old and new value (S1-W05, S5-W05). */
export interface AuditEntry { t: string; who: string; what: string; ref: string; field?: string; from?: string | null; to?: string | null }

// ---- Documents and extraction (steps 1 to 3) --------------------------------------------

export type DocumentKind = 'trade_confirmation' | 'sales_contract' | 'vessel_nomination' | 'q88' | 'vessel_update' | 'bank_quote' | 'insurance_policy' | 'other';
/** A stored file. It opens at /api/files/{id}. */
export interface StoredDoc {
  id: Id; kind: DocumentKind; fileName: string;
  /** Where the values were read from. 'body' means the email text, no attachment. */
  source: 'pdf' | 'body' | 'docx' | 'image' | 'upload';
  scanned: boolean;
  /** 'unreadable': nothing could be read, the user types the terms (Q-S1-M01-1). */
  extraction: 'read' | 'partial' | 'unreadable' | 'notEnglish';
  receivedAt: string; mailId: Id | null;
}
export type FieldDoc = 'tc' | 'contract' | 'q88';
export interface TcField {
  group: string; key: string; value: string; original: string; confidence: number; raw?: string; edited: boolean; checked: boolean;
  /** False when the value is not in the document. The value is then empty and the user types it. */
  found: boolean;
  /** Typed by hand on the review screen. */
  manual?: boolean;
  /** Worked out, not read (for example shipment dates from "AUG '25", Q-S1-F05-1). */
  worked?: boolean;
  /** The email body says something else than the PDF (Q2). The PDF value is used until the user picks. */
  bodyValue?: string | null;
  editedBy?: string; editedAt?: string;
}
/** Step 2 decision on a difference (Q4): accept with a reason, or reject. */
export type VarDecision = 'accepted' | 'rejected';
export interface CompareRow {
  field: string; tc: string; contract: string; kind: 'match' | 'var' | 'new' | 'info';
  decision?: VarDecision; note?: string; why?: string;
  /** Nature and size of the difference, for example "3 percentage points wider". */
  size?: string;
}
export interface ManualLine { key: string; value: string; confidence: number; state: 'pending' | 'approved' | 'edited' | 'rejected' }

/** A vessel nomination with its Q88 (S3-D01). A substitute is a new nomination; it never overwrites. */
export interface Nomination {
  id: Id; vesselName: string; imo: string | null;
  /** IMO number written in the nomination email, when it differs from the Q88 (Q-S3-A04-1). */
  emailImo: string | null;
  receivedAt: string; q88Doc: Id | null;
  dischargePort: string | null; contractRef: string | null;
  /** How the nomination is linked to this trade (Q-S3-F09-1). */
  linkState: 'auto' | 'confirmed';
  /** Extracted Q88 and nomination values for review, like TC fields. */
  fields: TcField[];
  insurance: { kind: 'P and I' | 'Hull and machinery'; insurer: string | null; expiry: string | null }[];
  status: 'pending' | 'approved' | 'notAccepted' | 'substituted';
  decidedBy?: string; decidedAt?: string; reason?: string;
}
/** One line of the Step 3 checklist. 'hand' means the system cannot decide; the user checks it. */
export interface CheckResult { id: Id; name: string; crit: string; actual: string; result: 'pass' | 'flag' | 'hand'; note: string }
export type VesselEventKind = 'nomination' | 'eta' | 'etd' | 'loading' | 'discharge' | 'portChange' | 'other';
/** One email on the vessel timeline (S3-A07). */
export interface VesselEvent {
  id: Id; t: string; from: string; what: string; kind: VesselEventKind;
  qtyMt?: number | null; port?: string | null; mailId?: Id | null;
  /** A port change waits for a user to accept it (Q-S3-A06-2). */
  accepted?: boolean;
}

// ---- Financing (step 4) -----------------------------------------------------------------

export type QuoteKey = 'fundingCode' | 'confPct' | 'tenorDays' | 'marginPct' | 'refRate' | 'validUntil' | 'remarks';
/** One bank's reply. Every value is a proposal Treasury confirms or edits (Q-S4-A04-2). */
export interface Quote {
  bank: Id; source: 'email' | 'attachment' | 'scanned' | 'hand'; mailId: Id | null; receivedAt: string;
  /** As the bank writes it; never made by the system (Q-S4-F03-1). */
  fundingCode: string | null;
  /** Confirmation cost, percent per year (Q-S4-F04-1). */
  confPct: number | null;
  tenorDays: number | null; marginPct: number | null;
  /** LIBOR, SOFR, Term-SOFR or the rate's name as the bank wrote it (Q-S4-F07-1). */
  refRate: string | null;
  /** ISO date. A quote past this date cannot be approved (Q-S4-F08-1). */
  validUntil: string | null;
  /** Handling or minimum charges as written (Q17). */
  remarks: string | null;
  edits: Partial<Record<QuoteKey, { from: string | null; by: string; at: string }>>;
  /** The bank's quantity changed after the quote (Q-S4-A06-2). */
  qtyChanged?: boolean;
}
export type RfqState = 'none' | 'sent' | 'received' | 'failed';
/** One value a revised TC or contract changes. */
export interface RevisionChange { key: string; label: string; from: string | null; to: string | null }
export interface Financing {
  id: Id; contractNo: string | null; vessel: string | null; createdAt: string;
  banks: Id[]; alloc: Record<Id, number>;
  /** open: Treasury works on it; submitted: waits for a second user; approved: LC drafts may be made (Q-S4-A06-1). */
  /** closed: the request was replaced, for example by a substituted vessel; commands on it are refused (Q-S4-M04-1). */
  status: 'open' | 'submitted' | 'approved' | 'closed';
  closedReason?: string | null; closedAt?: string | null;
  preparedBy?: string; submittedAt?: string; approvedBy?: string; approvedAt?: string; returnReason?: string | null;
  rfq: Record<Id, RfqState>; rfqSentAt: Record<Id, string>; rfqMail: Record<Id, Id>;
  quotes: Record<Id, Quote | null>;
}

// ---- LC preparation (step 5) ------------------------------------------------------------

/** Q13 statuses, plus on hold (allocation reopened) and cancelled (kept, never deleted). */
export type PackState = 'draft' | 'submitted' | 'approved' | 'sent' | 'issued' | 'onHold' | 'cancelled';
export interface PackDoc {
  templateId: Id | null; name: string; kind: TemplateKind;
  /** ready: filled from the bank template; missing: needs a file or a value; byHand: the user arranges it. */
  state: 'ready' | 'missing' | 'byHand';
  wordFileId?: Id | null; pdfFileId?: Id | null;
  /** Covering letter only: the names of the documents it encloses. */
  enclosures?: string[];
}
/** Values the user enters on each draft; the system never fills them (Q-S5-F12-1, F17 to F19, D08). */
export interface Declarations {
  fema: boolean; ogl: string | null; insuranceValue: number | null; policyFileId: Id | null; expiry: string | null;
}
export interface Pack {
  id: Id; bank: Id; state: PackState;
  /** The MT 700 fields as the server builds and checks them, in MT 700 order. */
  swift?: SwiftField[];
  /** Live mode, drafts only: why submit would be refused right now, as full sentences. */
  problems?: string[];
  /** Field edits on this draft, keyed by SwiftField.key. */
  edits: Record<string, string>;
  qty: number; amount: number; amountWords: string;
  fundingCode: string | null; confPct: number | null; tenorDays: number | null;
  declarations: Declarations; docs: PackDoc[];
  generatedAt?: string; preparedBy?: string; submittedBy?: string; submittedAt?: string;
  decidedBy?: string; decidedAt?: string; returnReason?: string | null; holdReason?: string | null;
  lcNo?: string | null; issuedOn?: string | null;
  /** When the approved pack was emailed to the bank, and by whom. */
  sentAt?: string | null; sentBy?: string | null;
}
/** sc: confirmed contract; mst: master data; fin: approved allocation; calc: worked out; tpl: bank template; user: typed on the draft. */
export type SourceTag = 'sc' | 'mst' | 'fin' | 'calc' | 'tpl' | 'user';
export interface SwiftField {
  key: string; label: string; tag: string; value: string; source: SourceTag; edited?: boolean;
  /** Cannot be edited on the draft; reopen the earlier step instead (Q-S5-A08-1). */
  locked?: boolean;
  /** Must have a value before the draft can be submitted. An empty required field shows "To fill". */
  required?: boolean;
  /** The confirmed contract value, when an edit makes the draft differ from it. */
  contractValue?: string;
  /** A short note from the server on where the value comes from or what to type. */
  hint?: string;
}

// ---- Trades ------------------------------------------------------------------------------

export interface Trade {
  id: Id; tc: string; supplier: Id; broker: string; brokerEmail: string; commodity: Id;
  /** null until the value is read from the TC or the contract; the screens then say "Not found yet". */
  qty: number | null; tol: number | null; price: number | null; origin: string; basis: string; shipment: string; payment: string;
  contractNo?: string | null; vessel?: string | null; loadPort?: Id | null; port: Id; eta?: string | null;
  /** Date the TC email was received, as shown. */
  received: string;
  /** Exact time the TC email was received, for the time-to-confirm measure. */
  receivedAt?: string | null;
  confirmedBy?: string | null; confirmedAt?: string | null;
  contractStatus: 'awaited' | 'received' | 'confirmed';
  owner: string; current: StepNo; status: Partial<Record<StepNo, StepState>>;
  doneNotes: Partial<Record<StepNo, string>>; emamiIssued?: boolean; waiting?: string; manual?: boolean;
  next: string; needsMe: boolean;
}
export interface TradeDetail extends Trade {
  documents: StoredDoc[];
  tcFields: TcField[];
  /** Contract terms card (S2-W05): Trade, Logistics, Finance, Legal and Quantity groups. */
  contractFields: TcField[];
  /** No TC exists for this contract: each line is reviewed on its own (S2-D01). */
  noTc: boolean;
  compare: CompareRow[]; manualLines: ManualLine[];
  /** A revised TC or contract arrived after confirmation; it never replaces the current one on its own (Q1, Q5). */
  pendingRevision?: { kind: 'tc' | 'contract'; mailId: Id; receivedAt: string; changes?: RevisionChange[] } | null;
  nominations: Nomination[];
  checks: CheckResult[];
  /** Reason given for each flagged or check-by-hand line the user accepts (Q-S3-A05-1). */
  accepted: Record<Id, string>;
  vesselEmails: VesselEvent[];
  voyageClosed?: boolean;
  financing?: Financing | null;
  /** Earlier requests that were closed, newest first (Q-S4-M04-1). */
  closedFinancing?: Financing[];
  packs: Pack[];
  log: AuditEntry[];
}

// ---- Mailbox -----------------------------------------------------------------------------

/** vu: vessel update (ETA, discharge, port change); other: not identified (Q-S1-A01-1). */
export type MailType = 'tc' | 'sc' | 'vn' | 'vu' | 'q88' | 'quote' | 'lc' | 'other';
export interface Mail {
  id: Id; box: 'in' | 'out'; from: string; name: string; subject: string; type: MailType; confidence: number;
  time: string; trade?: Id | null; step?: StepNo | null; state: 'new' | 'done' | 'waiting'; unread: boolean; kind?: string;
  body: string; file?: string | null; size?: string | null; scanned?: boolean; fileId?: Id | null;
  /** auto: linked by the system; confirmed: a user confirmed or chose the link; none: in the unlinked list. */
  linkState: 'auto' | 'confirmed' | 'none';
  /** Trades the user can pick from when the email is not linked. */
  candidates?: Id[];
  unlinkedReason?: string | null;
  /** Same TC number as an earlier email (Q1). */
  duplicateOf?: Id | null;
  bank?: Id | null;
  notRelevant?: boolean;
}

// ---- LC register, MIS and reports --------------------------------------------------------

export type LcStatus = 'Draft' | 'Submitted for approval' | 'Approved' | 'Sent to bank' | 'Issued';
export interface Lc {
  id: Id; no: string | null; issued: string | null; bank: Id; supplier: Id; commodity: string; qty: number; amount: number;
  tenorDays: number | null; status: LcStatus; trade: Id; vessel: string | null;
  /** Shown only to users with view rights on the financing area (Q-S6-A06-1); null otherwise. */
  fundingCode: string | null; confPct: number | null;
}
export interface ReportSchedule { every: 'day' | 'week' | 'month'; at: string; filters: Record<string, string> }
export interface ReportRun { at: string; fileName: string; url: string }
export interface Report { id: string; name: string; covers: string; schedule: ReportSchedule | null; runs: ReportRun[] }

export type Stage = 'Trade confirmation' | 'Contract' | 'Vessel' | 'Financing' | 'LC';
/** One row of the consolidated view: one per bank tranche; a trade with no allocation is one row (Q-S6-A02-1). */
export interface MisRow {
  tradeId: Id; tcNo: string; contractNo: string | null;
  supplier: string; supplierInMaster: boolean; commodity: string;
  qtyMt: number; priceUsd: number;
  /** Quantity and price come from the TC until the contract is confirmed (Q-S6-F05-1). */
  fromTc: boolean;
  vessel: string | null; dischargedMt: number | null;
  bank: Id | null; allocatedMt: number | null; fundingCode: string | null; confPct: number | null;
  lcNo: string | null; lcAmountUsd: number | null; lcStatus: LcStatus | null; stage: Stage;
  dates: {
    tcReceived: string | null; tcConfirmed: string | null; contractConfirmed: string | null; vesselApproved: string | null;
    allocationApproved: string | null; lcSubmitted: string | null; lcPackApproved: string | null; lcSent: string | null; lcIssued: string | null;
  };
}
/** Counts LCs with status Approved, Sent to bank or Issued only (Q-S6-A03-1). */
export interface SupplierStat { supplier: string; lcCount: number; totalUsd: number; avgConfPct: number | null; dischargedMt: number; onTime: number; delayed: number }
export interface BankStat { bank: Id; lcCount: number; lcValueUsd: number; avgConfPct: number | null }
/** The five measures in BRD section 7 (Q-S6-W05-1). Null when there is no data yet. */
export interface MisMeasures {
  tcToConfirmedHours: number | null; vesselToLcApprovedDays: number | null;
  editedSharePct: number | null; variancesPerTrade: number | null; unlinkedEmails: number;
}
export interface MisData { rows: MisRow[]; suppliers: SupplierStat[]; banks: BankStat[]; measures: MisMeasures }
export interface MisFilters { trade?: string; supplier?: string; commodity?: string; bank?: string; vessel?: string; stage?: string; status?: string; from?: string; to?: string }
export type ExportView = 'trades' | 'allocation' | 'pack' | 'lcs' | 'audit' | 'mis' | 'mis-suppliers' | 'mis-banks' | 'mis-compare' | 'mis-measures';

export interface Masters {
  suppliers: Supplier[]; banks: Bank[]; commodities: Commodity[]; ports: Port[]; vessels: Vessel[];
}
export interface EmailDraft { to: string; cc: string; subject: string; body: string; attachments: string[] }
