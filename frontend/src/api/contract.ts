// Purpose: the one interface every screen uses to talk to the backend. Two adapters implement it:
// mock (in-browser demo data) and live (Django REST under /api). API_CONTRACT.md lists the same calls.
import type {
  AuditEntry, EmailDraft, Lc, Mail, MailboxSettings, Masters, Me, Report, RoleMatrix, Rule, StepNo,
  Template, Thresholds, Trade, TradeDetail, User, Access, Supplier, Bank, Vessel, Commodity, Port, VarDecision, ManualLine,
} from './types';

/** Every change to a trade is one command, sent to POST /api/trades/{id}/actions. */
export type TradeAction =
  | { type: 'editField'; key: string; value: string }
  | { type: 'revertField'; key: string }
  | { type: 'checkField'; key: string }
  | { type: 'countersigned' }
  | { type: 'decideVariance'; field: string; decision: VarDecision | null; note?: string }
  | { type: 'setLine'; index: number; state: ManualLine['state']; value?: string }
  | { type: 'approveHighConfidenceLines' }
  | { type: 'ackCondition'; rule: string; accepted: boolean }
  | { type: 'addVesselItem'; key: string; value: string; toMaster: boolean }
  | { type: 'ignoreQ88Item' }
  | { type: 'setAllocation'; bank: string; qty: number }
  | { type: 'sendRfq'; bank: string; email: EmailDraft }
  | { type: 'lockAllocation'; reason?: string }
  | { type: 'editSwift'; bank: string; index: number; value: string }
  | { type: 'generatePack'; bank: string }
  | { type: 'reopenPack'; bank: string }
  | { type: 'emailPack'; bank: string; email: EmailDraft }
  | { type: 'recordLc'; bank: string; lcNo: string }
  | { type: 'approveStep'; step: StepNo; note?: string }
  | { type: 'undoApprove'; step: StepNo }
  | { type: 'rejectStep'; step: StepNo; reason: string }
  | { type: 'reopenStep'; step: StepNo; reason: string }
  | { type: 'requestNewVessel'; reason: string }
  | { type: 'remindCounterparty'; email: EmailDraft }
  | { type: 'reassign'; owner: string };

export type MasterKind = 'suppliers' | 'banks' | 'vessels' | 'commodities' | 'ports';
export type MasterRow = Supplier | Bank | Vessel | Commodity | Port;

export interface Api {
  me(): Promise<Me>;
  mailboxSettings(): Promise<MailboxSettings>;
  masters(): Promise<Masters>;
  rules(): Promise<Rule[]>;
  users(): Promise<User[]>;
  roleMatrix(): Promise<RoleMatrix>;
  templates(): Promise<Template[]>;
  audit(): Promise<AuditEntry[]>;
  reports(): Promise<Report[]>;
  trades(): Promise<Trade[]>;
  trade(id: string): Promise<TradeDetail>;
  mails(): Promise<Mail[]>;
  lcs(): Promise<Lc[]>;

  tradeAction(id: string, action: TradeAction): Promise<TradeDetail>;
  processMails(ids: string[]): Promise<{ processed: number }>;
  syncMailbox(): Promise<MailboxSettings>;
  saveMaster(kind: MasterKind, row: MasterRow): Promise<MasterRow>;
  saveRule(rule: Rule): Promise<Rule>;
  saveTemplate(t: Template): Promise<Template>;
  saveUser(u: User): Promise<User>;
  setAccess(area: number, role: number, access: Access): Promise<RoleMatrix>;
  saveThresholds(t: Thresholds): Promise<MailboxSettings>;
  downloadReport(id: string, filters: Record<string, string>): Promise<{ fileName: string }>;
}

/** Error a call raises when the server refuses it; message is safe to show to the user. */
export class ApiError extends Error {
  constructor(message: string, public status: number) { super(message); }
}
