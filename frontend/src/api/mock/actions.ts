// Purpose: applies one trade command to the mock database, the way the backend will.
// Errors: throws ApiError with a user-readable message when a rule blocks the command.
import { ApiError, type TradeAction } from '../contract';
import { qtyBand, STEP_NAMES } from '../domain';
import type { StepNo } from '../types';
import { advance, db, find, log, nowStamp, toDetail } from './state';

type Handler<K extends TradeAction['type']> = (id: string, a: Extract<TradeAction, { type: K }>) => void;
type Handlers = { [K in TradeAction['type']]: Handler<K> };

const field = (id: string, key: string) => db.tcFields[id].find((f) => f.key === key)!;
const pack = (id: string, bank: string) => db.packs[id].find((p) => p.bank === bank)!;
const outMail = (id: string, to: string, name: string, subject: string, kind: string, step: StepNo, body: string) =>
  db.mails.unshift({ id: 'o' + Date.now(), box: 'out', from: to, name: 'To: ' + name, subject, type: step === 4 ? 'quote' : 'lc', confidence: 100,
    time: 'Today, ' + nowStamp().slice(-5), trade: id, step, state: 'done', unread: false, kind, body });

function assertStepReady(id: string, step: StepNo) {
  const t = find.trade(id)!;
  if (t.status[step] !== 'active') throw new ApiError(`${STEP_NAMES[step]} is not open for approval.`, 409);
  if (step === 1 && db.tcFields[id]?.some((f) => !f.checked)) throw new ApiError('Some fields still need your check.', 409);
  if (step === 2 && db.compare[id]?.some((r) => r.kind === 'var' && (!r.decision || r.decision === 'amend'))) throw new ApiError('Decide on every variance first.', 409);
  if (step === 2 && db.manualLines[id]?.some((l) => l.state === 'pending' || l.state === 'rejected')) throw new ApiError('Every contract line must be approved first.', 409);
  if (step === 3) {
    const checks = toDetail(id).checks;
    if (checks.some((c) => c.result === 'fail')) throw new ApiError('This vessel fails a mandatory check.', 409);
    if (checks.some((c) => c.result === 'warn' && !db.accepted[id]?.[c.id])) throw new ApiError('Accept every condition first.', 409);
  }
}

const H: Handlers = {
  editField: (id, a) => { const f = field(id, a.key); f.value = a.value; f.edited = a.value !== f.original; if (f.edited) f.checked = true; },
  revertField: (id, a) => { const f = field(id, a.key); f.value = f.original; f.edited = false; f.checked = f.confidence >= db.mailbox.thresholds.high; },
  checkField: (id, a) => { field(id, a.key).checked = true; },
  countersigned: (id) => {
    const t = find.trade(id)!; t.status[1] = 'active'; t.waiting = undefined;
    db.mails.forEach((m) => { if (m.trade === id && m.box === 'out') m.state = 'done'; });
    log('Marked trade certificate as counter-signed', id);
  },
  decideVariance: (id, a) => {
    const r = db.compare[id].find((x) => x.field === a.field)!;
    r.decision = a.decision ?? undefined; r.note = a.decision ? a.note : undefined;
    if (a.decision) log(`${a.decision === 'accepted' ? 'Accepted' : a.decision === 'flagged' ? 'Flagged' : 'Requested amendment on'} ${a.field}: ${a.note ?? ''}`, id);
  },
  setLine: (id, a) => {
    const l = db.manualLines[id][a.index];
    if (a.value != null && a.value !== l.value) { l.value = a.value; l.state = 'edited'; } else l.state = a.state;
  },
  approveHighConfidenceLines: (id) => {
    db.manualLines[id].forEach((l) => { if (l.state === 'pending' && l.confidence >= db.mailbox.thresholds.high) l.state = 'approved'; });
  },
  ackCondition: (id, a) => { db.accepted[id][a.rule] = a.accepted; },
  addVesselItem: (id, a) => {
    const v = find.vessel(find.trade(id)!.vessel)!; v.extra.push([a.key, a.value]);
    if (db.q88Pending[id]?.[0] === a.key) db.q88Pending[id] = undefined;
    log(`Added vessel item ${a.key}${a.toMaster ? ' to the vessel master' : ' for this trade'}`, id);
  },
  ignoreQ88Item: (id) => { db.q88Pending[id] = undefined; },
  setAllocation: (id, a) => { if (db.financing[id].locked) throw new ApiError('The allocation is locked.', 409); db.financing[id].alloc[a.bank] = Math.max(0, Math.round(a.qty)); },
  sendRfq: (id, a) => {
    const f = db.financing[id]; if (f.rfq[a.bank] !== 'received') f.rfq[a.bank] = 'sent';
    const b = find.bank(a.bank); outMail(id, a.email.to, b.name, a.email.subject, 'RFQ sent by the system', 4, a.email.body);
    log(`Sent RFQ to ${b.name}`, id);
  },
  lockAllocation: (id, a) => {
    const t = find.trade(id)!, f = db.financing[id], total = f.banks.reduce((s, b) => s + (f.alloc[b] ?? 0), 0), band = qtyBand(t);
    if (total < band.lo || total > band.hi) throw new ApiError(`Allocate between ${band.lo} and ${band.hi} MT first.`, 409);
    f.locked = true; db.packs[id] = f.banks.map((bank) => ({ bank, state: 'draft', edits: {} }));
    advance(id, 4, `Allocation locked: ${f.banks.map((b) => `${f.alloc[b].toLocaleString('en-US')} MT ${find.bank(b).short}`).join(', ')}${a.reason ? ' (' + a.reason + ')' : ''}`);
  },
  editSwift: (id, a) => { const p = pack(id, a.bank); if (a.value.trim()) p.edits[a.index] = a.value.trim(); else delete p.edits[a.index]; },
  generatePack: (id, a) => { const p = pack(id, a.bank); p.state = 'generated'; p.generatedAt = nowStamp(); log(`Generated LC pack for ${find.bank(a.bank).short}`, id); },
  reopenPack: (id, a) => { pack(id, a.bank).state = 'draft'; },
  emailPack: (id, a) => {
    const b = find.bank(a.bank); pack(id, a.bank).state = 'sent';
    outMail(id, a.email.to, b.name, a.email.subject, 'LC pack sent by the system', 5, `LC pack with ${a.email.attachments.length} documents sent to ${a.email.to}.`);
    log(`Emailed LC pack to ${b.name}`, id);
  },
  recordLc: (id, a) => {
    if (!a.lcNo.trim()) throw new ApiError('Enter the LC number.', 400);
    const p = pack(id, a.bank), t = find.trade(id)!, f = db.financing[id];
    p.state = 'issued'; p.lcNo = a.lcNo.trim();
    db.lcs.unshift({ no: p.lcNo, issued: '17 Dec 2026', bank: a.bank, supplier: t.supplier, commodity: find.commodity(t.commodity).code, qty: f.alloc[a.bank], amount: f.alloc[a.bank] * t.price, tenor: f.tenor, maturity: 'On B/L date + 180 days', maturityDays: 999, status: 'Issued', trade: id });
    log(`Recorded LC ${p.lcNo} from ${find.bank(a.bank).short}`, id);
    if (db.packs[id].every((x) => x.state === 'issued')) { t.status[5] = 'done'; t.doneNotes[5] = 'All LCs issued, 17 Dec 2026'; }
  },
  approveStep: (id, a) => {
    assertStepReady(id, a.step);
    const msg = { 1: 'Trade confirmation confirmed', 2: 'Contract approved and linked to the trade', 3: 'Vessel approved', 4: 'Allocation locked', 5: 'LC packs completed' }[a.step];
    advance(id, a.step, msg + (a.note ? ` (${a.note})` : ''));
  },
  undoApprove: (id, a) => {
    const t = find.trade(id)!; t.status[a.step] = 'active'; delete t.status[(a.step + 1) as StepNo]; t.current = a.step; log(`Undid approval of step ${a.step}`, id);
  },
  rejectStep: (id, a) => log(`Rejected step ${a.step}: ${a.reason}`, id),
  reopenStep: (id, a) => {
    const t = find.trade(id)!; for (let s = a.step + 1; s <= 5; s++) delete t.status[s as StepNo];
    t.status[a.step] = 'active'; t.current = a.step; if (a.step <= 4 && db.financing[id]) db.financing[id].locked = false;
    log(`Reopened step ${a.step}: ${a.reason}`, id);
  },
  requestNewVessel: (id, a) => log(`Requested a new vessel: ${a.reason}`, id),
  remindCounterparty: (id, a) => log(`Sent reminder to ${a.email.to}`, id),
  reassign: (id, a) => { find.trade(id)!.owner = a.owner; log(`Reassigned to ${a.owner}`, id); },
};

export function applyAction(id: string, a: TradeAction) {
  if (!find.trade(id)) throw new ApiError('Trade not found.', 404);
  (H[a.type] as (id: string, a: TradeAction) => void)(id, a);
}
