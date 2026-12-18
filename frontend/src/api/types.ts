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
export type Area = 'mailbox' | 'trade' | 'vessel' | 'financing' | 'lc' | 'mis' | 'admin' | 'lc_plan' | 'go_ahead';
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
export interface Company {
  applicant: string; rfqCc: string; mailDomain: string;
  /** Gets the reminder for the go-ahead, and the quote request while the app does not ask the banks itself (D34, D35). */
  financeEmail: string;
  /** Whether the app asks the banks for quotes itself; off means finance does it (D35). */
  askBanks: boolean;
  /** Whether a second person must approve the LC documents in the app (Q10, D36). */
  packCheck: boolean;
}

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
/** One Word template in a bank's document set (P-M04). */
export interface BankTemplate { id: Id; name: string; kind: TemplateKind; fileName: string; updatedAt: string }
export interface BankText { presentation: string; charges: string; instructions: string }
export interface Bank {
  id: Id; name: string; short: string; swift: string; branch: string | null; email: string;
  role: 'Issuing' | 'Reimbursing' | 'Confirming';
  /** The email template used for a quote request to this bank. Null: the shared text is used. */
  rfqTemplateId: Id | null;
  /** The bank's own LC document set. LC creation stops for a bank with none (Q-S5-A04-1). */
  templates: BankTemplate[];
  /** The bank's own wording for MT 700 fields 48 (presentation period), 71B (charges) and 78 (instructions to the bank). Empty text means not set. */
  bankText: BankText;
}
export interface Commodity { id: Id; code: string; hs: string | null; name: string; origins: string | null; spec: string | null }
/** code: the port's own code in the master, empty when not set. */
export interface Port { id: Id; name: string; code: string; country: string; type: 'Load' | 'Discharge' | 'Load and discharge'; draft: number | null; isps: boolean | null }
export interface Vessel {
  imo: string; name: string; flag: string; built: number | null; dwt: number | null; tankCbm: number | null; draft: number | null;
  cls: string | null; inClass: boolean | null; pi: string | null; piIG: boolean | null; coating: string | null; isps: boolean | null; sanctions: string | null;
  last3: string[]; cleanLast3: boolean | null; owner: string | null; priorNames: string | null; drydock: string | null; piCover: string | null;
  sire: string | null; tradesWithEmami: number | null; pump: string | null; loa: string | null; heating: string | null;
  extra: [string, string][];
}
/**
 * A vessel check with a limit the admin sets: vessel age and demurrage. Both lines are on the
 * step 3 checklist; an empty limit means the line is checked by hand.
 */
export interface Rule { id: Id; name: string; on: boolean; limit?: number | null; max?: number | null; crit: string }
export interface User { id: Id; name: string; email: string; role: string; title: string; last: string; active: boolean }
export interface RoleMatrix { roles: string[]; areas: { area: string; key: Area; access: Access[] }[] }
export interface Template { id: Id; name: string; used: string; subject: string; body: string }
/** One audit line. A field edit carries the old and new value (S1-W05, S5-W05). */
export interface AuditEntry { t: string; who: string; what: string; ref: string; field?: string; from?: string | null; to?: string | null }

// ---- Documents and extraction (steps 1 to 3) --------------------------------------------

export type DocumentKind = 'trade_confirmation' | 'sales_contract' | 'vessel_nomination' | 'q88' | 'vessel_update' | 'bank_quote' | 'lc_plan' | 'cost_statement' | 'insurance_policy' | 'other';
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
  field: string; tc: string; contract: string; kind: 'match' | 'var' | 'new';
  decision?: VarDecision; note?: string; why?: string;
  /** Nature and size of the difference, for example "3 percentage points wider". */
  size?: string;
}
export interface ManualLine {
  key: string; value: string; confidence: number; state: 'pending' | 'approved' | 'edited' | 'rejected';
  /** The value was typed by a person, not read from the contract. */
  manual?: boolean;
}

/** A vessel nomination with its Q88 (S3-D01). A substitute is a new nomination; it never overwrites. */
export interface Nomination {
  id: Id; vesselName: string; imo: string | null;
  /** IMO number written in the nomination email, when it differs from the Q88 (Q-S3-A04-1). */
  emailImo: string | null;
  receivedAt: string; q88Doc: Id | null;
  dischargePort: string | null; contractRef: string | null;
  /** The discharge port a user chose from the port master. */
  portName?: string | null; portCode?: string | null;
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
  /** Who forwarded the email. from and t are then the original sender and time. */
  forwardedBy?: string | null;
  /** The sent time of the original email could not be read, so t is when the email arrived. A person checks the date. */
  dateUnsure?: boolean;
}
/** The review of one vessel in play (pending or approved): its checklist, reasons and timeline. */
export interface VesselReview {
  nomination: Id; checks: CheckResult[];
  /** Reason given for each flagged or check-by-hand line the user accepts (Q-S3-A05-1). */
  accepted: Record<Id, string>;
  vesselEmails: VesselEvent[]; voyageClosed: boolean;
}

// ---- LC plan and funding quote (step 4) ---------------------------------------------------

/** One version of the LC plan, an Excel file of finance (D31). */
export interface PlanVersion {
  id: Id; no: number; file: string | null; sender: string | null; receivedAt: string; lines: number; mailId: Id | null;
  /** needsColumns: a user must say which column is which. notUsed: reason says why. */
  status: 'inUse' | 'replaced' | 'needsColumns' | 'notUsed'; reason: string | null;
  /** The version was left out, for example because a colleague outside finance sent it. A user can still put it in use. */
  canUse?: boolean;
}
export type PaymentKind = 'usance' | 'sight' | 'cad' | '';
export interface Payment { kind: PaymentKind; days: number | null; text: string }
/** Where an LC line stands, in the order it normally moves. */
export type LineState = 'free' | 'missing' | 'quote' | 'goAhead' | 'ready' | 'given' | 'issued' | 'cad';
export type PartKey = 'conf' | 'interim' | 'ra';
/** One part of a funding quote. rate is null when this user may not see rates. */
export interface QuotePart { bank: string; rate: string | null; confidence: number | null; checked: boolean; terms?: RateTerms | null }
/** What the rate is made of, as the bank wrote it (D43). margin is in percent. */
export interface RateTerms { base: string | null; margin: number | null; minimum: string | null; days: number | null }
/** match: the email names this LC line only in part, so a person confirms that the quote belongs to it. */
export type QuoteCheck = PartKey | 'validUntil' | 'match';
/** The funding quote of one LC line: up to three parts, each from its own bank (D34). */
export interface FundingQuote {
  conf: QuotePart | null; interim: QuotePart | null; ra: QuotePart | null;
  /** null: the quote has no end date. */
  validUntil: string | null; fundingCode: string | null;
  source: 'email' | 'hand' | 'banks'; mailId: Id | null; receivedAt: string | null; by: string | null;
  /** Values nobody checked yet. They stop the go-ahead. */
  toCheck: QuoteCheck[];
  /** What in the email does not fit the LC line, as full sentences. */
  doubts: string[];
  endsBeforeLcDate: boolean; expired: boolean;
  /** A later email of finance that is not used, because the quote was typed or has the go-ahead. */
  newerMailId: Id | null;
  /** byEmail: the final quote email of finance was the go-ahead itself (D41). */
  goAhead: { by: string; at: string; byEmail?: boolean } | null;
  costStatement: { fileId: Id; name: string } | null;
}
/** One planned LC (D31). Names the document has and the masters do not are in the *Text values; the id is then null. */
export interface PlanLine {
  id: Id; name: string; trade: Id | null; tradeName: string | null; vessel: string | null; nomination: Id | null;
  /** The vessels of the trade, when it has more than one. */
  vesselChoices: { id: Id; name: string }[];
  bank: Id | null; bankText: string | null; supplier: Id | null; supplierText: string | null; commodity: Id | null; commodityText: string | null;
  /** ISO day. The LC does not go to the bank before it (D32). */
  date: string | null;
  qty: number | null; rate: number | null; value: number | null; currency: string;
  payment: Payment; state: LineState;
  /** What finance cannot quote without, in plain words. */
  waitingFor: string[];
  /** True after the LC application was given to the bank. Nothing can change then. */
  locked: boolean; givenOn: string | null; lcNo: string | null;
  changedBy: string | null; fromVersion: number | null; quote: FundingQuote | null;
}
export interface PlanLineDetail extends PlanLine { history: { t: string; who: string; what: string }[] }
export type PlanKey = 'date' | 'bank' | 'supplier' | 'vessel' | 'qty' | 'rate' | 'payment' | 'commodity' | 'currency';
/** One difference between the version in use and the one before it. question is set while a user must decide. */
export interface PlanChange {
  id: Id; line: Id; lineName: string; label: string; what: string; from: string | null; to: string | null; confidence: number | null;
  /** The value the change is about; missing for a whole line. */
  key?: PlanKey | '' | null;
  question: 'conflict' | 'lowConfidence' | 'missing' | null; ask: string | null; yes: string | null; no: string | null;
  result: string | null; why: string | null;
}
/** Which sheet and row hold the column names, and which column each value comes from. */
export interface ColumnMap { sheet: string; headerRow: number; columns: Record<string, string> }
/** The choice of which column is which: once for a format the system does not know yet, or to correct a wrong choice.
 *  titles has the same places as rows; a column name that repeats has its group name in front (D43). */
export interface PlanColumns {
  version: Id; file: string; fields: { key: string; label: string; needed: boolean }[]; sheets: { name: string; rows: string[][]; titles: string[][] }[];
  saved: ColumnMap | null; suggested: ColumnMap | null; missing: string[];
}
export interface Plan {
  versions: PlanVersion[]; lines: PlanLine[]; changes: PlanChange[]; openQuestions: number;
  columns: PlanColumns | null;
}
/** The email that asks finance for the quotes of a trade's lines, while the app does not ask the banks itself.
 *  problem says why it did not go out. */
export interface QuoteRequest { to: string; subject: string; body: string; lines: Id[]; sentAt: string | null; problem: string | null }
/** The quote request to one bank before the lines and the parts are chosen: {lines} and {parts} are still in the text.
 *  problem says why no email can go to this bank. */
export interface BankMail { bank: Id; to: string; subject: string; body: string; problem: string | null }
/** One question to one bank about one LC line (D35). */
export interface BankAsk {
  id: Id; line: Id; bank: Id; parts: PartKey[]; state: 'queued' | 'sent' | 'failed' | 'replied' | string; sentAt: string | null; failure: string | null;
  reply: ({ validUntil: string | null; mailId: Id | null; at: string | null } & Record<PartKey, string | null>) | null;
}
/** The quantity of the trade's lines against the contract. text says what is wrong, when ok is false. */
export interface LineTotals { total: number; low: number | null; high: number | null; ok: boolean; text: string | null }
/** One value a revised TC or contract changes. */
export interface RevisionChange { key: string; label: string; from: string | null; to: string | null }
// ---- LC preparation (step 5) ------------------------------------------------------------

/** draft: values only. documents: the bank's documents are made. given: the signed papers are with the bank,
 *  which locks the LC line (D36). */
export type PackState = 'draft' | 'documents' | 'submitted' | 'approved' | 'given' | 'issued';
export interface PackDoc {
  templateId: Id | null; name: string; kind: TemplateKind;
  /** ready: filled from the bank template; missing: needs a file or a value; byHand: the user arranges it. */
  state: 'ready' | 'missing' | 'byHand';
  wordFileId?: Id | null; pdfFileId?: Id | null;
  /** The Word file was made but its PDF was not. The pack cannot be submitted until it is there. */
  pdfMissing?: boolean;
  /** Covering letter only: the names of the documents it encloses. */
  enclosures?: string[];
}
/** Values the user enters on each draft; the system never fills them (Q-S5-F12-1, F17 to F19, D08). */
export interface Declarations {
  fema: boolean;
  /** Values the bank's FEMA form asks for, by name. An empty one must be filled before submit. */
  femaValues: Record<string, string>;
  ogl: string | null; insuranceValue: number | null; policyFileId: Id | null; expiry: string | null;
}
/** The LC application of one LC line. It exists as soon as the line is linked to a trade (D33). */
export interface Pack {
  id: Id; line: Id;
  /** null when the plan names a bank that is not in the Bank Master. */
  bank: Id | null; vessel: string | null; state: PackState;
  /** The MT 700 fields as the server builds and checks them, in MT 700 order. */
  swift: SwiftField[];
  /** Why the bank's documents cannot be made yet, as full sentences: step 2 or 3 is open, the total
   *  quantity is wrong, or the go-ahead is missing. */
  blocks: string[];
  /** What is still missing on the application itself, as full sentences. */
  problems: string[];
  /** True while a second person must approve the documents in the app (a company setting). */
  needsCheck: boolean;
  /** Field edits on this application, keyed by SwiftField.key. */
  edits: Record<string, string>;
  qty: number; amount: number; amountWords: string;
  fundingCode: string | null; tenorDays: number | null;
  declarations: Declarations; docs: PackDoc[];
  generatedAt?: string | null; preparedBy?: string | null; submittedBy?: string | null; submittedAt?: string | null;
  decidedBy?: string | null; decidedAt?: string | null; returnReason?: string | null;
  /** The day the signed application was given to the bank, and who recorded it. */
  givenOn?: string | null; givenBy?: string | null;
  lcNo?: string | null; issuedOn?: string | null;
  /** The last email copy of the documents: sending one is optional and changes no state. */
  sentAt?: string | null; sentBy?: string | null; sendFailure?: string | null;
}
/** sc: confirmed contract; mst: master data; fin: LC plan and funding quote; calc: worked out; tpl: bank template; user: typed on the draft. */
export type SourceTag = 'sc' | 'mst' | 'fin' | 'calc' | 'tpl' | 'user';
export interface SwiftField {
  key: string; label: string; tag: string; value: string; source: SourceTag; edited?: boolean;
  /** Cannot be edited on the draft; reopen the earlier step instead (Q-S5-A08-1). */
  locked?: boolean;
  /** Must have a value before the draft can be submitted. An empty required field shows "To fill". */
  required?: boolean;
  /** The confirmed contract value, when an edit makes the draft differ from it. */
  contractValue?: string | null;
  /** What the contract says on this field, for a field whose text comes from the master data or the bank. */
  contractText?: string | null;
  /** A short note from the server on where the value comes from or what to type. */
  hint?: string | null;
  /** Something a person must check or fill, for example a SWIFT code typed on the draft. */
  flag?: string | null;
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
/** A revised document that waits for a decision. reading names it: the decision is sent with it, so a
 *  newer document that arrives meanwhile is never decided by mistake. waiting counts all that wait. */
export interface PendingRevision { kind: 'tc' | 'contract'; reading: number; waiting: number; mailId: Id | null; receivedAt: string; changes?: RevisionChange[] }
export interface TradeDetail extends Trade {
  documents: StoredDoc[];
  tcFields: TcField[];
  /** Contract terms card (S2-W05): Trade, Logistics, Finance, Legal and Quantity groups. */
  contractFields: TcField[];
  /** No TC exists for this contract: each line is reviewed on its own (S2-D01). */
  noTc: boolean;
  compare: CompareRow[]; manualLines: ManualLine[];
  /** A revised TC or contract arrived after confirmation; it never replaces the current one on its own (Q1, Q5). */
  pendingRevision?: PendingRevision | null;
  /** Every nomination, newest first, with the ones not accepted or substituted. */
  nominations: Nomination[];
  /** One review for each vessel in play, newest first. A contract can ship on more than one vessel. */
  vessels: VesselReview[];
  /** The LC lines of this trade, in plan order. */
  lines: PlanLine[];
  /** Lines that belong to no trade yet, with the same supplier and commodity as this one. */
  suggestedLines: PlanLine[];
  lineTotals: LineTotals;
  /** What "Complete financing" still needs. */
  financing: { ready: boolean; reasons: string[] };
  quoteRequest: QuoteRequest | null;
  /** Asking the banks from the app (D35). texts: each LC line as the email describes it. */
  bankAsks: { on: boolean; texts: Record<Id, string>; banks: BankMail[]; asks: BankAsk[] };
  /** Empty for a user who may not view LC applications. */
  packs: Pack[];
  log: AuditEntry[];
}

// ---- Mailbox -----------------------------------------------------------------------------

/** vu: vessel update (ETA, discharge, port change); plan: LC plan of finance; quote: funding quote;
 *  other: not identified (Q-S1-A01-1). */
export type MailType = 'tc' | 'sc' | 'vn' | 'vu' | 'q88' | 'plan' | 'quote' | 'lc' | 'other';
export interface MailFile { file: string; size: string | null; fileId: Id }
export interface Mail {
  id: Id; box: 'in' | 'out'; from: string; name: string; subject: string; type: MailType; confidence: number;
  time: string; trade?: Id | null; step?: StepNo | null; state: 'new' | 'done' | 'waiting'; unread: boolean; kind?: string;
  body: string; file?: string | null; size?: string | null; scanned?: boolean; fileId?: Id | null;
  /** Every attached file; file, size and fileId are the first one. */
  files: MailFile[];
  /** The document is not in English, so its values are typed by hand. */
  notEnglish?: boolean;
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

export type LcStatus = 'Draft' | 'Submitted for approval' | 'Approved' | 'Given to bank' | 'Issued';
export interface Lc {
  id: Id; no: string | null; issued: string | null; bank: Id | null; supplier: Id; commodity: string; qty: number; amount: number;
  tenorDays: number | null; status: LcStatus; trade: Id;
  /** The LC line of the plan this LC belongs to, and its name, for example "LC-12". */
  line: Id | null; name: string | null;
  /** The day the signed application was given to the bank. */
  givenOn: string | null;
  /** The broker's TC number of the trade. */
  tc: string;
  /** Marks on records made before the LC plan. They count in no total. */
  onHold?: boolean; cancelled?: boolean; vessel: string | null;
  /** Shown only to users with view rights on the financing area (Q-S6-A06-1); null otherwise. */
  fundingCode: string | null; confPct: number | null;
}
export interface ReportSchedule { every: 'day' | 'week' | 'month'; at: string; filters: Record<string, string> }
export interface ReportRun { at: string; fileName: string; url: string }
export interface Report {
  id: string; name: string; covers: string; schedule: ReportSchedule | null; runs: ReportRun[];
  /** The last scheduled run that did not work; null when the last one worked. */
  failure: { at: string; message: string } | null;
  /** Whether this user's role may download the report. */
  canRun: boolean;
}

export type Stage = 'Trade confirmation' | 'Contract' | 'Vessel' | 'Financing' | 'LC';
/** One row of the consolidated view: one per LC line; a trade with no LC line is one row (Q-S6-A02-1). */
export interface MisRow {
  tradeId: Id; tcNo: string; contractNo: string | null;
  supplier: string; supplierInMaster: boolean;
  /** As the document writes it, and the name in the commodity master when it is matched. */
  commodity: string; commodityMaster: string | null;
  qtyMt: number | null; priceUsd: number | null;
  /** Quantity and price come from the TC until the contract is confirmed (Q-S6-F05-1). */
  fromTc: boolean;
  vessel: string | null; dischargedMt: number | null;
  bank: Id | null; allocatedMt: number | null; fundingCode: string | null;
  /** The confirmation rate of the funding quote in % per year, when the rate is a percentage. */
  confPct: number | null;
  lcNo: string | null; lcAmountUsd: number | null; lcStatus: LcStatus | null; stage: Stage;
  dates: {
    tcReceived: string | null; tcConfirmed: string | null; contractConfirmed: string | null; vesselApproved: string | null;
    allocationApproved: string | null; lcSubmitted: string | null; lcPackApproved: string | null; lcSent: string | null; lcIssued: string | null;
  };
}
/** Counts LCs with status Approved, Given to bank or Issued only (Q-S6-A03-1). */
export interface SupplierStat { supplier: string; supplierId: Id | null; supplierInMaster: boolean; lcCount: number; totalUsd: number; avgConfPct: number | null; dischargedMt: number; onTime: number; delayed: number }
export interface BankStat { bank: Id; lcCount: number; lcValueUsd: number; avgConfPct: number | null }
/** The five measures in BRD section 7 (Q-S6-W05-1). Null when there is no data yet. */
export interface MisMeasures {
  tcToConfirmedHours: number | null; vesselToLcApprovedDays: number | null;
  editedSharePct: number | null; variancesPerTrade: number | null; unlinkedEmails: number;
  /** What the unlinked email count covers, when it is not the filtered trades. */
  unlinkedEmailsScope: string | null;
}
/** One choice of a filter list: value is what the filter sends. inMaster is false for a name only the documents have. */
export interface MisChoice { value: string; label: string; inMaster: boolean }
export interface MisData {
  rows: MisRow[]; suppliers: SupplierStat[]; banks: BankStat[]; measures: MisMeasures;
  choices: { suppliers: MisChoice[]; vessels: MisChoice[] };
}
export interface MisFilters { trade?: string; supplier?: string; commodity?: string; bank?: string; vessel?: string; stage?: string; status?: string; from?: string; to?: string }
/** The filters of an Excel export. pick is a list, because a supplier name can hold a comma. */
export type ExportFilters = Record<string, string | string[]>;
export type ExportView = 'trades' | 'plan' | 'pack' | 'lcs' | 'audit' | 'mis' | 'mis-suppliers' | 'mis-banks' | 'mis-compare' | 'mis-measures';

export interface Masters {
  suppliers: Supplier[]; banks: Bank[]; commodities: Commodity[]; ports: Port[]; vessels: Vessel[];
}
export interface EmailDraft { to: string; cc: string; subject: string; body: string; attachments: string[] }
