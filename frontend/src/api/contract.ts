// Purpose: the one interface every screen uses to talk to the backend. live.ts implements it over
// Django REST under /api. API_CONTRACT.md lists the same calls.
// Rule: only RFQ emails and the LC pack email leave the system, each only when a user presses send
// (D17, Q-P-X20-1). No other action sends an email.
import type {
  Access, AuditEntry, Bank, Commodity, Company, Declarations, DocumentKind, EmailDraft, ExportView, FieldDoc, Lc, Lists, Mail,
  MailboxSettings, MailType, ManualLine, Masters, Me, MisData, MisFilters, Port, QuoteKey, Report, ReportSchedule,
  RoleMatrix, Rule, StepNo, Supplier, Template, Thresholds, Trade, TradeDetail, User, VarDecision, Vessel,
} from './types';

/** Every change to a trade is one command, sent to POST /api/trades/{id}/actions. */
export type TradeAction =
  // Steps 1 and 2: review of extracted fields. doc defaults to 'tc'.
  | { type: 'editField'; doc?: FieldDoc; key: string; value: string }
  | { type: 'revertField'; doc?: FieldDoc; key: string }
  | { type: 'checkField'; doc?: FieldDoc; key: string }
  /** Q2: the email body and the PDF differ; the user picks one. */
  | { type: 'pickValue'; doc?: FieldDoc; key: string; from: 'pdf' | 'body' }
  | { type: 'countersigned' }
  /** Q4: accept a difference (reason required) or reject it. null clears the decision. */
  | { type: 'decideVariance'; field: string; decision: VarDecision | null; note?: string }
  | { type: 'setLine'; index: number; state: ManualLine['state']; value?: string }
  | { type: 'approveHighConfidenceLines' }
  /** Q1, Q5: a revised TC or contract. Accepting it reopens step 2 and every later step. */
  | { type: 'decideRevision'; accept: boolean; reason: string }
  // Step 3: vessel.
  | { type: 'confirmNominationLink'; nomination: string }
  /** Q-S3-A05-1: a flagged or check-by-hand line is accepted with a reason; null withdraws it. */
  | { type: 'ackCondition'; rule: string; reason: string | null }
  /** The vessel is not accepted. No email is sent; the user asks the seller outside the system. */
  | { type: 'rejectVessel'; nomination: string; reason: string }
  | { type: 'acceptPortChange'; event: string }
  | { type: 'closeVoyage'; reason: string }
  // Step 4: financing (Treasury).
  | { type: 'addAllocationBank'; bank: string }
  | { type: 'removeAllocationBank'; bank: string }
  | { type: 'setAllocation'; bank: string; qty: number }
  | { type: 'sendRfq'; bank: string; email: EmailDraft }
  /** Confirms or edits one quote value; on a bank with no quote it starts a quote typed by hand. */
  | { type: 'editQuote'; bank: string; key: QuoteKey; value: string | null }
  | { type: 'submitAllocation' }
  /** Q-S4-A06-1: approved by a different user from the one who submitted it. */
  | { type: 'approveAllocation' }
  | { type: 'returnAllocation'; reason: string }
  /** Q-S4-A07-1: LC drafts made from it go on hold. */
  | { type: 'reopenAllocation'; reason: string }
  // Step 5: LC preparation.
  /** Makes one LC draft per allocated bank. Blocked while live drafts exist (Q-S5-A02-1). */
  | { type: 'createLc' }
  /** Cancels on-hold drafts (kept as cancelled) and makes new ones from the approved allocation. */
  | { type: 'remakeLc'; reason: string }
  | { type: 'editSwift'; bank: string; key: string; value: string }
  | { type: 'setDeclaration'; bank: string; key: keyof Declarations; value: string | number | boolean | null }
  | { type: 'generatePack'; bank: string }
  | { type: 'submitPack'; bank: string }
  /** Q10: approved by a different user from the one who prepared it. */
  | { type: 'approvePack'; bank: string }
  | { type: 'returnPack'; bank: string; reason: string }
  /** Only for an approved pack, and only when the user presses send (Q-S5-X04-1). */
  | { type: 'emailPack'; bank: string; email: EmailDraft }
  /** Q12: typed by the user after the bank issues the LC. */
  | { type: 'recordLc'; bank: string; lcNo: string; issuedOn: string }
  // Any step.
  | { type: 'approveStep'; step: 1 | 2 | 3; note?: string }
  | { type: 'undoApprove'; step: StepNo }
  /** Leaves the step unconfirmed with a reason. No email is sent. */
  | { type: 'rejectStep'; step: StepNo; reason: string }
  | { type: 'reopenStep'; step: StepNo; reason: string }
  | { type: 'reassign'; owner: string };

export type MasterKind = 'suppliers' | 'banks' | 'vessels' | 'commodities' | 'ports';
export type MasterRow = Supplier | Bank | Vessel | Commodity | Port;
/** A change to one email in the mailbox. */
export interface MailPatch { trade?: string | null; type?: MailType; notRelevant?: boolean; confirmLink?: boolean }

export interface Api {
  me(): Promise<Me>;
  mailboxSettings(): Promise<MailboxSettings>;
  masters(): Promise<Masters>;
  rules(): Promise<Rule[]>;
  lists(): Promise<Lists>;
  company(): Promise<Company>;
  users(): Promise<User[]>;
  roleMatrix(): Promise<RoleMatrix>;
  templates(): Promise<Template[]>;
  audit(): Promise<AuditEntry[]>;
  reports(): Promise<Report[]>;
  trades(): Promise<Trade[]>;
  trade(id: string): Promise<TradeDetail>;
  mails(): Promise<Mail[]>;
  lcs(): Promise<Lc[]>;
  mis(filters: MisFilters): Promise<MisData>;

  tradeAction(id: string, action: TradeAction): Promise<TradeDetail>;
  processMails(ids: string[]): Promise<{ processed: number }>;
  updateMail(id: string, patch: MailPatch): Promise<Mail>;
  /** Manual upload (D12, D13). With no trade, a sales contract starts a contract-only trade. */
  upload(file: File, kind: DocumentKind, trade?: string): Promise<Mail>;
  syncMailbox(): Promise<MailboxSettings>;
  saveMaster(kind: MasterKind, row: MasterRow): Promise<MasterRow>;
  /** Adds or replaces a Word template in a bank's document set. The old file is kept (Q-S5-A05-1). */
  uploadBankTemplate(bank: string, file: File, kind: string, name: string, replaces?: string): Promise<Bank>;
  removeBankTemplate(bank: string, template: string): Promise<Bank>;
  saveRule(rule: Rule): Promise<Rule>;
  saveLists(lists: Lists): Promise<Lists>;
  saveCompany(c: Pick<Company, 'applicant' | 'rfqCc'>): Promise<Company>;
  saveTemplate(t: Template): Promise<Template>;
  saveUser(u: User): Promise<User>;
  setAccess(area: number, role: number, access: Access): Promise<RoleMatrix>;
  saveThresholds(t: Thresholds): Promise<MailboxSettings>;
  downloadReport(id: string, filters: Record<string, string>): Promise<{ fileName: string; url: string }>;
  saveReportSchedule(id: string, schedule: ReportSchedule | null): Promise<Report>;
  /** Excel file of exactly the rows and columns on screen, with the filters applied. */
  exportView(view: ExportView, filters: Record<string, string>): Promise<{ fileName: string; url: string }>;
  /** Ends the session: POST /api/auth/logout, then the browser goes to the sign-in page. */
  signOut(): Promise<void>;
}

/** Error a call raises when the server refuses it; message is safe to show to the user. */
export class ApiError extends Error {
  constructor(message: string, public status: number) { super(message); }
}

/** Where a stored or generated file opens (PDF and images inline, other types download). */
export const fileUrl = (id: string) => `/api/files/${encodeURIComponent(id)}`;
