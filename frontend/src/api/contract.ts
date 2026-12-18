// Purpose: the one interface every screen uses to talk to the backend. live.ts implements it over
// Django REST under /api. API_CONTRACT.md lists the same calls.
// Rule: nothing leaves the system for a bank unless a user reads the email and presses send (D17). The only
// other emails go to Emami's own finance team: the quote request and the go-ahead reminder (D34).
import type {
  AuditEntry, Bank, Commodity, Company, Declarations, DocumentKind, EmailDraft, ExportFilters, ExportView, FieldDoc, Lc, Lists, Mail,
  MailboxSettings, MailType, ManualLine, Masters, Me, MisData, MisFilters, PartKey, Payment, Plan, PlanColumns, PlanLineDetail, Port, Report, ReportSchedule,
  RoleMatrix, Rule, StepNo, Supplier, Template, Thresholds, Trade, TradeDetail, User, VarDecision, Vessel,
} from './types';

/** Every change to a trade is one command, sent to POST /api/trades/{id}/actions. */
export type TradeAction =
  // Steps 1 to 3: review of extracted fields. doc defaults to 'tc'. nomination names the vessel for
  // doc 'q88'; it is needed when the contract ships on more than one vessel.
  | { type: 'editField'; doc?: FieldDoc; key: string; value: string; nomination?: string }
  | { type: 'revertField'; doc?: FieldDoc; key: string; nomination?: string }
  | { type: 'checkField'; doc?: FieldDoc; key: string; nomination?: string }
  /** Q2: the email body and the PDF differ; the user picks one. */
  | { type: 'pickValue'; doc?: FieldDoc; key: string; from: 'pdf' | 'body'; nomination?: string }
  /** Links a seller that is not in the Supplier Master to a supplier that is. Open at every step. */
  | { type: 'linkSupplier'; supplier: string }
  | { type: 'countersigned' }
  /** Q4: accept a difference (reason required) or reject it. null clears the decision. */
  | { type: 'decideVariance'; field: string; decision: VarDecision | null; note?: string }
  | { type: 'setLine'; index: number; state: ManualLine['state']; value?: string }
  | { type: 'approveHighConfidenceLines' }
  /** Q1, Q5: a revised TC or contract. Accepting it reopens the step and every later one. reading is
   *  the id from pendingRevision, so only the document on screen is decided. */
  | { type: 'decideRevision'; accept: boolean; reason: string; reading: number }
  // Step 3: vessel.
  | { type: 'confirmNominationLink'; nomination: string }
  /** Q-S3-A05-1: a flagged or check-by-hand line is accepted with a reason; null withdraws it. */
  | { type: 'ackCondition'; rule: string; reason: string | null; nomination?: string }
  /** The vessel is not accepted. No email is sent; the user asks the seller outside the system. */
  | { type: 'rejectVessel'; nomination: string; reason: string }
  | { type: 'acceptPortChange'; event: string }
  /** The contract also ships on an earlier vessel that a later nomination took the place of. */
  | { type: 'keepVessel'; nomination: string }
  | { type: 'closeVoyage'; reason: string; nomination?: string }
  // Step 4: the funding quote of each LC line (Treasury and Finance).
  /** One part or more; a null part is not used. checked: a person compared the value with the email. The list at the
   *  end does the same for the end date and for the match with the LC line. */
  | { type: 'saveQuote'; line: string; parts: Record<PartKey, { bank: string; rate: string; checked: boolean } | null>; validUntil: string | null; fundingCode?: string | null; checked?: ('validUntil' | 'match')[] }
  | { type: 'giveGoAhead'; lines: string[] }
  | { type: 'takeBackGoAhead'; line: string }
  /** Sends the quote request to finance again. Only while asking the banks is off; the first one goes by itself. */
  | { type: 'sendQuoteRequest' }
  /** Emails finance to ask for the go-ahead. */
  | { type: 'askGoAhead' }
  | { type: 'setCostStatement'; line: string; fileId: string | null }
  /** One email to one bank about one or more LC lines, sent after finance checked it (D35). */
  | { type: 'askBank'; lines: string[]; bank: string; parts: PartKey[]; email: Omit<EmailDraft, 'attachments'> }
  | { type: 'chooseReplies'; line: string; choices: Partial<Record<PartKey, string>> }
  // Step 5: the LC application of each LC line.
  | { type: 'editSwift'; line: string; key: string; value: string }
  /** femaValues is merged by name: a null value removes the name. */
  | { type: 'setDeclaration'; line: string; key: keyof Declarations; value: string | number | boolean | Record<string, string | null> | null }
  | { type: 'generatePack'; line: string }
  | { type: 'submitPack'; line: string }
  /** Q10: approved by a different user from the one who prepared it. */
  | { type: 'approvePack'; line: string }
  | { type: 'returnPack'; line: string; reason: string }
  /** The signed papers were given to the bank by hand on this day. Locks the LC line (D36). */
  | { type: 'giveToBank'; line: string; date: string }
  /** An optional copy for the bank. It changes no state. */
  | { type: 'emailPack'; line: string; email: EmailDraft }
  /** Q12: typed by the user after the bank issues the LC. */
  | { type: 'recordLc'; line: string; lcNo: string; issuedOn: string }
  // Any step.
  | { type: 'approveStep'; step: 1 | 2 | 3 | 4; note?: string }
  | { type: 'undoApprove'; step: StepNo }
  /** Leaves the step unconfirmed with a reason. No email is sent. */
  | { type: 'rejectStep'; step: StepNo; reason: string }
  | { type: 'reopenStep'; step: StepNo; reason: string }
  | { type: 'reassign'; owner: string };

/** The values of an LC line a user can change. trade null takes the line off its trade; vessel is the id of
 *  one of the trade's vessels, or a name while the line has no trade. */
export interface LineChanges { trade?: string | null; vessel?: string; supplier?: string; bank?: string; qty?: number; rate?: number; currency?: string; date?: string; payment?: Pick<Payment, 'kind' | 'days'> }
/** Every change to the LC plan is one command, sent to POST /api/plan/actions. */
export type PlanAction =
  /** confirm: the user saw what differs from the approved quote (409 QUOTE_DIFFERS) and goes on (D42). */
  | { type: 'changeLine'; line: string; changes: LineChanges; confirm?: boolean }
  | { type: 'linkLines'; trade: string; lines: string[]; confirm?: boolean }
  /** Gives the approved quote of one LC line to another one, also of another trade (D42). */
  | { type: 'moveQuote'; line: string; to: string; confirm?: boolean }
  | { type: 'answerChange'; change: string; yes: boolean }
  | { type: 'mapColumns'; version: string; sheet: string; headerRow: number; columns: Record<string, string> }
  /** Puts a version in use that the system left out. */
  | { type: 'useVersion'; version: string };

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

  plan(): Promise<Plan>;
  planLine(id: string): Promise<PlanLineDetail>;
  /** The columns of the version in use, to correct a wrong choice (D43). */
  planColumns(version: string): Promise<PlanColumns>;
  /** Answers the new plan; message says what the change removed, for example the go-ahead. */
  planAction(action: PlanAction): Promise<Plan & { message?: string }>;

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
  saveCompany(c: Omit<Company, 'mailDomain'>): Promise<Company>;
  saveTemplate(t: Template): Promise<Template>;
  saveUser(u: User): Promise<User>;
  saveThresholds(t: Thresholds): Promise<MailboxSettings>;
  downloadReport(id: string, filters: Record<string, string>): Promise<{ fileName: string; url: string }>;
  saveReportSchedule(id: string, schedule: ReportSchedule | null): Promise<Report>;
  /** Excel file of exactly the rows and columns on screen, with the filters applied. */
  exportView(view: ExportView, filters: ExportFilters): Promise<{ fileName: string; url: string }>;
  /** Ends the session: POST /api/auth/logout, then the browser goes to the sign-in page. */
  signOut(): Promise<void>;
}

/** Error a call raises when the server refuses it; message is safe to show to the user. code names the reason. */
export class ApiError extends Error {
  constructor(message: string, public status: number, public code = '') { super(message); }
}

/** Where a stored or generated file opens (PDF and images inline, other types download). */
export const fileUrl = (id: string) => `/api/files/${encodeURIComponent(id)}`;
