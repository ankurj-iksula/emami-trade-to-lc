// Purpose: mock store and commands for steps 1 to 3 and the mailbox: TC and contract review,
// differences, revisions, vessel nominations, the vessel checklist and the vessel timeline, plus
// email links and manual uploads. It applies the same business rules the backend applies and throws
// ApiError with a sentence the user can act on when a rule blocks a command.
// Rules: the user confirms every extracted value (PM R3); nothing is guessed; no email is sent from
// steps 1 to 3 (Q-P-X20-1); a repeated or revised document never replaces the current one on its own
// (Q1, Q5); every edit is logged with the old and the new value (S1-W05).
import { ApiError, type MailPatch } from '@/api/contract';
import { CONTRACT_KEYS, type ContractKey } from '@/api/domain';
import { COMPARE_TERMS, TC_REQUIRED, fieldLabel } from '@/api/rules/fields';
import { numberIn, parseDay, vesselChecks } from '@/api/rules/vessel';
import type { CompareRow, DocumentKind, FieldDoc, Id, Mail, MailType, ManualLine, Nomination, RevisionChange, StepNo, StoredDoc, TcField, TradeDetail, VesselEvent } from '@/api/types';
import { backToDraft } from './area5';
import * as S from './seed123';
import { db, find, log, me, nowStamp, type Handlers } from './state';

type Part123 = Pick<TradeDetail, 'documents' | 'tcFields' | 'contractFields' | 'noTc' | 'compare' | 'manualLines' | 'pendingRevision' | 'nominations' | 'vessels'>;

interface Nom extends S.NomSeed { }
interface Store {
  docs: StoredDoc[]; tc: TcField[]; contract: TcField[]; noTc: boolean; master?: TcField;
  lines: Record<string, ManualLine['state']>;
  decisions: Record<string, S.Decision>; revision: S.Revision | null;
  nominations: Nom[]; accepted: Record<string, string>; events: VesselEvent[]; closed: boolean;
}

// ---- Store -------------------------------------------------------------------------------

const blank = (): Store => ({ docs: [], tc: [], contract: [], noTc: false, lines: {}, decisions: {}, revision: null, nominations: [], accepted: {}, events: [], closed: false });
const store: Record<string, Store> = {};
for (const [id, s] of Object.entries(structuredClone(S.seed))) store[id] = { ...blank(), ...s, noTc: !!s.noTc, revision: s.revision ?? null };
const st = (id: string) => (store[id] ??= blank());

let seq = 100;
const nextId = (prefix: string) => `${prefix}-${++seq}`;
const high = () => db.mailbox.thresholds.high;
const TODAY = () => nowStamp().slice(0, 11);
const need = (ok: unknown, msg: string, status = 409): void => { if (!ok) throw new ApiError(msg, status); };
const reasonOf = (r: string | null | undefined) => { const x = (r ?? '').trim(); need(x, 'Please give a reason.', 400); return x; };
const tradeOf = (id: string) => { const t = find.trade(id); need(t, 'Trade not found.', 404); return t!; };

/** Whether a field counts as checked: by a person, or read with high confidence and nothing to resolve. */
const isChecked = (f: TcField) => f.checked || (f.found && !f.worked && f.bodyValue == null && !f.manual && f.confidence >= high());
const view = (f: TcField): TcField => ({ ...f, checked: isChecked(f) });
const valueOf = (fields: TcField[], key: string) => fields.find((f) => f.key === key)?.value ?? '';

// ---- Steps 1 and 2: comparison ------------------------------------------------------------

const norm = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();
const fmtN = (n: number) => n.toLocaleString('en-US', { maximumFractionDigits: 2 });

/** Whether two values mean the same, and the size of the difference where numbers allow it (Q4: no tolerance). */
function sameTerm(field: string, tc: string[], co: string[]): { same: boolean; size?: string } {
  if (field === 'Shipment period') {
    const [a1, a2, b1, b2] = [parseDay(tc[0]), parseDay(tc[1]), parseDay(co[0]), parseDay(co[1])];
    if (a1 == null || a2 == null || b1 == null || b2 == null) return { same: norm(tc.join(' ')) === norm(co.join(' ')) };
    if (a1 === b1 && a2 === b2) return { same: true };
    const day = 86_400_000;
    const parts: string[] = [];
    if (a1 !== b1) parts.push(`The contract starts ${Math.abs(b1 - a1) / day} days ${b1 > a1 ? 'later' : 'earlier'}.`);
    if (a2 !== b2) parts.push(`The contract ends ${Math.abs(b2 - a2) / day} days ${b2 > a2 ? 'later' : 'earlier'}.`);
    return { same: false, size: parts.join(' ') };
  }
  if (field === 'Quantity' || field === 'Price' || field === 'Tolerance') {
    const a = numberIn(tc[0]); const b = numberIn(co[0]);
    if (a == null || b == null) return { same: norm(tc[0]) === norm(co[0]) };
    if (a === b) return { same: true };
    const d = Math.abs(b - a);
    if (field === 'Tolerance') return { same: false, size: `${fmtN(d)} percentage points ${b > a ? 'wider' : 'narrower'} in the contract.` };
    const pct = a ? ` (${fmtN(Math.round((d / a) * 1000) / 10)} percent)` : '';
    return { same: false, size: field === 'Quantity' ? `The contract is ${fmtN(d)} MT ${b > a ? 'more' : 'less'}${pct}.` : `The contract price is USD ${fmtN(d)} per MT ${b > a ? 'higher' : 'lower'}${pct}.` };
  }
  return { same: norm(tc[0]) === norm(co[0]) };
}

/** Step 2 comparison: only the terms the TC also has; the shipment period is one joined row. */
function compare(id: string): CompareRow[] {
  const s = st(id);
  if (s.noTc || !s.tc.length || !s.contract.length) return [];
  const rows: CompareRow[] = [];
  for (const term of COMPARE_TERMS) {
    const tcF = term.tc.map((k) => s.tc.find((f) => f.key === k));
    if (tcF.some((f) => !f)) continue;
    const tcV = tcF.map((f) => f!.value);
    const coV = term.contract.map((k) => valueOf(s.contract, k));
    const join = (v: string[]) => (v.every((x) => !x) ? '' : v.length === 2 ? `${v[0] || 'Not found'} to ${v[1] || 'Not found'}` : v[0]);
    const tcText = join(tcV); const coText = join(coV);
    if (!tcText && !coText) continue;
    let kind: CompareRow['kind']; let size: string | undefined;
    if (!tcText) { kind = 'new'; size = 'The TC does not state it. The contract does.'; }
    else if (!coText) { kind = 'var'; size = 'The contract does not state it.'; }
    else { const r = sameTerm(term.field, tcV, coV); kind = r.same ? 'match' : 'var'; size = r.size; }
    const d = kind === 'var' || kind === 'new' ? s.decisions[term.field] : undefined;
    rows.push({ field: term.field, tc: tcText || 'Not found in the TC', contract: coText || 'Not found in the contract', kind, decision: d?.decision, note: d?.note, why: S.natures[`${id}:${term.field}`], size });
  }
  return rows;
}

function manualLines(id: string): ManualLine[] {
  const s = st(id);
  if (!s.noTc) return [];
  return s.contract.map((f) => ({ key: fieldLabel('contract', f.key), value: f.value || 'Not found in the contract', confidence: f.confidence, state: s.lines[f.key] ?? 'pending' }));
}

// ---- Step 3: nominations, checklist, timeline ------------------------------------------------

/** The nomination under review: the latest one that is pending or approved. */
const currentNom = (id: string) => [...st(id).nominations].reverse().find((n) => n.status === 'pending' || n.status === 'approved');

function nomView(id: string, n: Nom): Nomination {
  const v = (k: string) => valueOf(n.fields, k) || null;
  const done = find.trade(id)?.status[3] === 'done';
  return {
    id: n.id, vesselName: v('vesselName') ?? '', imo: v('imo'), emailImo: emailImoDiff(v('imo'), v('emailImo')), receivedAt: n.receivedAt, q88Doc: n.q88Doc,
    dischargePort: v('dischargePort'), contractRef: v('contractRef'), linkState: n.linkState, fields: n.fields.map(view),
    insurance: [{ kind: 'P and I', insurer: v('piClub'), expiry: v('piExpiry') }, { kind: 'Hull and machinery', insurer: v('hmInsurer'), expiry: v('hmExpiry') }],
    status: n.status === 'approved' && !done ? 'pending' : n.status, decidedBy: n.decidedBy, decidedAt: n.decidedAt, reason: n.reason,
  };
}

/** The IMO number in the nomination email, given only when it is not the one in the Q88. */
const emailImoDiff = (imo: string | null, email: string | null) => (email && imo && (email.replace(/\D/g, '') !== imo.replace(/\D/g, '')) ? email : null);

const sortedEvents = (id: string) => [...st(id).events].sort((a, b) => (parseDay(a.t) ?? 0) - (parseDay(b.t) ?? 0));

/** The date insurance is judged against (Q8): the latest ETA on the timeline or in the nomination, else today. */
function judgeDate(id: string, n: Nom): { date: string; label: 'the vessel ETA' | 'today' } {
  const etas = sortedEvents(id).filter((e) => e.kind === 'eta').map((e) => /\d{1,2} [A-Z][a-z]{2} \d{4}/.exec(e.what)?.[0]).filter(Boolean) as string[];
  const eta = etas.at(-1) || valueOf(n.fields, 'eta') || find.trade(id)?.eta;
  return eta ? { date: eta, label: 'the vessel ETA' } : { date: TODAY(), label: 'today' };
}

function checks(id: string) {
  const n = currentNom(id); const t = find.trade(id);
  if (!n || !t) return [];
  const values = Object.fromEntries(n.fields.map((f) => [f.key, f.value]));
  const j = judgeDate(id, n);
  return vesselChecks({ values, qtyMt: t.qty ?? 0, tolPct: t.tol ?? 0, judgeDate: j.date, judgeLabel: j.label }, db.rules, db.lists);
}

// ---- Read model ------------------------------------------------------------------------------

/** What a waiting revision would change: each term with the current value and the revised one (Q1, Q5). */
function revisionChanges(rev: S.Revision, s: Store): RevisionChange[] {
  const doc: FieldDoc = rev.kind === 'tc' ? 'tc' : 'contract';
  const fields = rev.kind === 'tc' ? s.tc : s.contract;
  return Object.entries(rev.values)
    .map(([key, to]) => ({ key, label: fieldLabel(doc, key), from: shown(doc, key, valueOf(fields, key)) || null, to: shown(doc, key, to) || null }))
    .filter((c) => c.from !== c.to);
}

/** The commodity choice of a contract with no TC; it is made in step 2. */
function chosen(s: Store): TcField[] {
  if (!s.noTc || !s.contract.length) return [];
  const written = valueOf(s.contract, 'commodity');
  const fit = db.commodities.find((c) => c.name === written || c.code === written);
  s.master ??= { group: 'Trade', key: 'commodityMaster', value: '', original: '', confidence: 0, raw: fit?.id ?? '', edited: false, checked: false, found: false };
  return [s.master];
}

/** The review of the vessel in play. The test data has one vessel for each trade. */
function reviews(id: string): TradeDetail['vessels'] {
  const n = currentNom(id); const s = st(id);
  return n ? [{ nomination: n.id, checks: checks(id), accepted: { ...s.accepted }, vesselEmails: sortedEvents(id), voyageClosed: s.closed }] : [];
}

/** The steps 1 to 3 part of a trade's detail. */
export function detail123(id: string): Part123 {
  const s = st(id);
  return {
    documents: structuredClone(s.docs), tcFields: s.tc.map(view), contractFields: [...s.contract, ...chosen(s)].map(view), noTc: s.noTc,
    compare: compare(id), manualLines: manualLines(id),
    pendingRevision: s.revision ? { kind: s.revision.kind, mailId: s.revision.mailId, receivedAt: s.revision.receivedAt, reading: 1, waiting: 1, changes: revisionChanges(s.revision, s) } : null,
    nominations: [...s.nominations].reverse().map((n) => nomView(id, n)), vessels: reviews(id),
  };
}

// ---- Keeping the trade record in line with the reviewed documents --------------------------------

/** Copies the TC values to the trade list while the contract is not confirmed. */
function syncFromTc(id: string) {
  const t = find.trade(id); const s = st(id);
  if (!t || t.status[2] === 'done' || !s.tc.length) return;
  const v = (k: string) => valueOf(s.tc, k);
  t.tc = v('tcNumber') || 'Not found in the TC';
  t.qty = numberIn(v('quantity')) ?? 0; t.price = numberIn(v('price')) ?? 0;
  const tol = numberIn(v('tolerance')); if (tol != null) t.tol = Math.abs(tol);
  t.origin = v('origin'); t.payment = v('payment');
  if (v('basis')) t.basis = v('basis');
  t.shipment = v('shipmentFrom') && v('shipmentTo') ? `${v('shipmentFrom')} to ${v('shipmentTo')}` : '';
  if (v('commodityMaster')) t.commodity = v('commodityMaster');
}

/** Copies the confirmed contract values to the trade list (S2-A05). */
function syncFromContract(id: string) {
  const t = find.trade(id)!; const s = st(id);
  const v = (k: ContractKey) => (s.noTc && s.lines[k] === 'rejected' ? '' : valueOf(s.contract, k));
  if (v('contractNo')) t.contractNo = v('contractNo');
  const q = numberIn(v('quantity')); if (q != null) t.qty = q;
  const p = numberIn(v('price')); if (p != null) t.price = p;
  const tol = numberIn(v('tolerance')); if (tol != null) t.tol = Math.abs(tol);
  if (v('payment')) t.payment = v('payment');
  if (v('origin')) t.origin = v('origin');
  if (v('parity')) t.basis = v('parity');
  if (v('shipmentFrom') && v('latestShipment')) t.shipment = `${v('shipmentFrom')} to ${v('latestShipment')}`;
  if (s.master?.value) t.commodity = s.master.value;
  t.contractStatus = 'confirmed';
}

/** Throws ApiError (409) when step 1, 2 or 3 cannot be approved yet. Called right before the step is
 *  marked done, so it also writes the approved values (trade record, approved nomination). */
export function assertReady123(id: string, step: 1 | 2 | 3): void {
  const t = tradeOf(id); const s = st(id);
  if (step === 1) {
    need(s.tc.length && !s.noTc, 'There is no trade confirmation to confirm.');
    need(s.revision?.kind !== 'tc', 'A revised TC is waiting. Accept it or reject it first.');
    // The demo TCs hold the shipment window as two dates; the single text field is live only.
    const missing = TC_REQUIRED.filter((k) => k !== 'shipmentWindow' && !valueOf(s.tc, k));
    need(!missing.length, `${missing.length} required ${missing.length === 1 ? 'field is' : 'fields are'} not found: ${missing.map((k) => fieldLabel('tc', k)).join(', ')}. Type ${missing.length === 1 ? 'it' : 'them'} before you confirm.`);
    need(valueOf(s.tc, 'commodityMaster'), 'Choose the commodity from the commodity master before you confirm.');
    const diff = s.tc.filter((f) => f.bodyValue != null && !f.checked);
    need(!diff.length, `The email body and the PDF differ on ${diff.map((f) => fieldLabel('tc', f.key)).join(', ')}. Pick the value to use.`);
    const open = s.tc.filter((f) => !isChecked(f));
    need(!open.length, `${open.length} ${open.length === 1 ? 'field still needs' : 'fields still need'} your check: ${open.map((f) => fieldLabel('tc', f.key)).join(', ')}.`);
    syncFromTc(id);
    return;
  }
  if (step === 2) {
    need(t.status[1] === 'done' || t.status[1] === 'skipped', 'Confirm the trade confirmation first.');
    need(s.contract.length, 'The contract has not arrived yet. Upload it, or wait for it in the trade mailbox.');
    need(s.revision?.kind !== 'contract', 'A revised contract is waiting. Accept it or reject it first.');
    if (s.noTc) {
      const open = s.contract.filter((f) => !s.lines[f.key] || s.lines[f.key] === 'pending');
      need(!open.length, `${open.length} contract ${open.length === 1 ? 'line is' : 'lines are'} still to review.`);
      need(valueOf(chosen(s), 'commodityMaster'), 'Choose the commodity from the commodity master.');
    } else {
      const rows = compare(id).filter((r) => r.kind === 'var' || r.kind === 'new');
      const open = rows.filter((r) => !r.decision);
      need(!open.length, `${open.length} ${open.length === 1 ? 'difference is' : 'differences are'} still to decide: ${open.map((r) => r.field).join(', ')}.`);
      const rejected = rows.filter((r) => r.decision === 'rejected');
      need(!rejected.length, `You rejected the difference on ${rejected.map((r) => r.field).join(', ')}. Ask the seller for a revised contract outside the system, then accept the revised contract here.`);
      const unchecked = s.contract.filter((f) => !isChecked(f));
      need(!unchecked.length, `${unchecked.length} contract ${unchecked.length === 1 ? 'term still needs' : 'terms still need'} your check.`);
    }
    syncFromContract(id);
    return;
  }
  need(t.status[2] === 'done', 'Approve the contract in step 2 first. A vessel can be approved only after the contract.');
  const n = currentNom(id);
  need(n, 'No vessel is nominated for this trade yet.');
  const open = n!.fields.filter((f) => !isChecked(f));
  need(!open.length, `${open.length} vessel ${open.length === 1 ? 'detail still needs' : 'details still need'} your check: ${open.map((f) => fieldLabel('q88', f.key)).join(', ')}.`);
  need(n!.linkState === 'confirmed', 'Confirm the link between the nomination and this contract first.');
  const unexplained = checks(id).filter((c) => c.result !== 'pass' && !s.accepted[c.id]);
  need(!unexplained.length, `Give a reason for each line that is flagged or checked by hand: ${unexplained.map((c) => c.name).join(', ')}.`);
  n!.status = 'approved'; n!.decidedBy = me().name; n!.decidedAt = nowStamp(); n!.reason = undefined;
  const imo = valueOf(n!.fields, 'imo'); if (imo) t.vessel = imo;
}

// ---- Commands ----------------------------------------------------------------------------------

/** The fields a command on a reviewed document works on, after checking that its step is open. */
function fieldsFor(id: string, doc: FieldDoc = 'tc'): TcField[] {
  const t = tradeOf(id); const s = st(id);
  if (doc === 'tc') { need(t.status[1] === 'active', 'Step 1 is closed. Reopen it to change the trade confirmation.'); return s.tc; }
  if (doc === 'contract') { need(t.status[2] === 'active', 'Step 2 is not open. The contract can be changed only while step 2 is open.'); return [...s.contract, ...chosen(s)]; }
  need(t.status[3] === 'active', 'Step 3 is not open. The vessel details can be changed only while step 3 is open.');
  const n = currentNom(id); need(n, 'No vessel is nominated for this trade yet.');
  return n!.fields;
}
const fieldIn = (fields: TcField[], key: string) => { const f = fields.find((x) => x.key === key); need(f, 'This field is not on the document.', 404); return f!; };
const shown = (_doc: FieldDoc, key: string, v: string) => (key === 'commodityMaster' ? db.commodities.find((c) => c.id === v)?.name ?? v : v);
const after = (id: string, doc: FieldDoc) => { if (doc === 'tc') syncFromTc(id); };

/** Accepting a revision reopens the step and every later one (Q1, Q5). */
function reopenFrom(id: string, step: StepNo, reason: string) {
  const t = tradeOf(id);
  for (let k = step + 1; k <= 5; k++) delete t.status[k as StepNo];
  t.status[step] = 'active'; t.current = step;
  backToDraft(id, reason);
}

export const h123: Partial<Handlers> = {
  editField: (id, a) => {
    const doc = a.doc ?? 'tc'; const f = fieldIn(fieldsFor(id, doc), a.key); const label = fieldLabel(doc, a.key);
    const value = a.value.trim();
    need(value, `Type a value for ${label}.`, 400);
    if (a.key === 'commodityMaster') need(db.commodities.some((c) => c.id === value), 'Choose a commodity from the commodity master.', 400);
    if (value === f.value) return;
    const from = f.value;
    f.value = value; f.checked = true; f.editedBy = me().name; f.editedAt = nowStamp();
    if (f.found) f.edited = value !== f.original; else f.manual = true;
    log(`Changed ${label} from ${from ? `"${shown(doc, a.key, from)}"` : 'empty'} to "${shown(doc, a.key, value)}"${f.manual ? ', entered by hand' : ''}`, id, { field: label, from: from ? shown(doc, a.key, from) : null, to: shown(doc, a.key, value) });
    after(id, doc);
  },
  revertField: (id, a) => {
    const doc = a.doc ?? 'tc'; const f = fieldIn(fieldsFor(id, doc), a.key); const label = fieldLabel(doc, a.key);
    const from = f.value;
    f.value = f.original; f.edited = false; f.manual = false; f.checked = false; f.editedBy = undefined; f.editedAt = undefined;
    log(`Restored ${label} to the value read from the document`, id, { field: label, from: from ? shown(doc, a.key, from) : null, to: f.original ? shown(doc, a.key, f.original) : null });
    after(id, doc);
  },
  checkField: (id, a) => {
    const doc = a.doc ?? 'tc'; const f = fieldIn(fieldsFor(id, doc), a.key); const label = fieldLabel(doc, a.key);
    if (doc === 'tc') need(f.value || !(TC_REQUIRED as string[]).includes(a.key), `${label} is required. Type it before you check it.`, 400);
    need(f.bodyValue == null || f.checked, `The email body and the PDF differ on ${label}. Pick the value to use.`, 400);
    f.checked = true;
    log(f.value ? `Checked ${label}` : `Confirmed that ${label} is not in the document`, id);
  },
  pickValue: (id, a) => {
    const doc = a.doc ?? 'tc'; const f = fieldIn(fieldsFor(id, doc), a.key); const label = fieldLabel(doc, a.key);
    need(f.bodyValue != null, `The email body and the PDF give the same ${label}.`, 400);
    const from = f.value;
    f.value = a.from === 'body' ? f.bodyValue! : f.original; f.edited = f.value !== f.original; f.checked = true; f.editedBy = me().name; f.editedAt = nowStamp();
    log(`Used the ${a.from === 'body' ? 'email body' : 'PDF'} value of ${label}: ${f.value}`, id, { field: label, from, to: f.value });
    after(id, doc);
  },
  decideVariance: (id, a) => {
    const t = tradeOf(id); need(t.status[2] === 'active', 'Step 2 is not open.');
    const row = compare(id).find((r) => r.field === a.field);
    need(row && (row.kind === 'var' || row.kind === 'new'), 'This term is not a difference.', 404);
    const s = st(id);
    if (a.decision === null) { delete s.decisions[a.field]; log(`Cleared the decision on the ${a.field} difference`, id); return; }
    const note = reasonOf(a.note);
    s.decisions[a.field] = { decision: a.decision, note, by: me().name, at: nowStamp() };
    log(`${a.decision === 'accepted' ? 'Accepted' : 'Rejected'} the ${a.field} difference (TC: ${row!.tc}. Contract: ${row!.contract}): ${note}`, id);
  },
  setLine: (id, a) => {
    const t = tradeOf(id); const s = st(id);
    need(t.status[2] === 'active' && s.noTc, 'Line review is only for a contract with no trade confirmation while step 2 is open.');
    const f = s.contract[a.index]; need(f, 'This line is not on the contract.', 404);
    const label = fieldLabel('contract', f.key);
    if (a.state === 'edited') {
      const value = (a.value ?? '').trim(); need(value, `Type a value for ${label}.`, 400);
      const from = f.value; f.value = value; f.checked = true; f.editedBy = me().name; f.editedAt = nowStamp();
      if (f.found) f.edited = value !== f.original; else f.manual = true;
      log(`Changed ${label} from ${from ? `"${from}"` : 'empty'} to "${value}"`, id, { field: label, from: from || null, to: value });
    } else log(`${a.state === 'approved' ? 'Approved' : a.state === 'rejected' ? 'Rejected' : 'Reset'} the contract line ${label}`, id);
    s.lines[f.key] = a.state;
  },
  approveHighConfidenceLines: (id) => {
    const t = tradeOf(id); const s = st(id);
    need(t.status[2] === 'active' && s.noTc, 'Line review is only for a contract with no trade confirmation while step 2 is open.');
    const list = s.contract.filter((f) => f.found && f.confidence >= high() && (s.lines[f.key] ?? 'pending') === 'pending');
    need(list.length, 'No high confidence line is waiting.');
    list.forEach((f) => { s.lines[f.key] = 'approved'; });
    log(`Approved ${list.length} high confidence contract lines`, id);
  },
  decideRevision: (id, a) => {
    const s = st(id); const rev = s.revision;
    need(rev, 'No revised document is waiting for this trade.');
    const reason = reasonOf(a.reason);
    const what = rev!.kind === 'tc' ? 'TC' : 'contract';
    const mail = db.mails.find((m) => m.id === rev!.mailId);
    if (mail) { mail.state = 'done'; mail.unread = false; }
    s.revision = null;
    if (!a.accept) { log(`Rejected the revised ${what}. The current ${what} stays: ${reason}`, id); return; }
    const fields = rev!.kind === 'tc' ? s.tc : s.contract;
    for (const [key, value] of Object.entries(rev!.values)) {
      const f = fields.find((x) => x.key === key);
      const label = fieldLabel(rev!.kind === 'tc' ? 'tc' : 'contract', key);
      log(`Revised ${what}: ${label} from "${f?.value ?? ''}" to "${value}"`, id, { field: label, from: f?.value ?? null, to: value });
      if (f) Object.assign(f, { value, original: value, found: true, edited: false, manual: false, checked: false, bodyValue: undefined });
      else fields.push({ group: S.groupOf(rev!.kind === 'tc' ? 'tc' : 'contract', key), key, value, original: value, confidence: 90, edited: false, checked: false, found: true });
    }
    s.decisions = {};
    const step: StepNo = rev!.kind === 'tc' ? 1 : 2;
    reopenFrom(id, step, reason);
    const t = tradeOf(id);
    if (rev!.kind === 'contract') t.contractStatus = 'received';
    else syncFromTc(id);
    log(`Accepted the revised ${what} and reopened step ${step}: ${reason}`, id);
  },
  confirmNominationLink: (id, a) => {
    const t = tradeOf(id); const n = st(id).nominations.find((x) => x.id === a.nomination);
    need(n, 'This nomination is not on the trade.', 404);
    need(t.status[3] === 'active', 'Step 3 is not open.');
    if (n!.linkState === 'confirmed') return;
    n!.linkState = 'confirmed';
    log(`Confirmed that the nomination of ${valueOf(n!.fields, 'vesselName') || 'the vessel'} belongs to contract ${t.contractNo ?? t.tc}`, id);
  },
  ackCondition: (id, a) => {
    const t = tradeOf(id); need(t.status[3] === 'active', 'Step 3 is not open.');
    const line = checks(id).find((c) => c.id === a.rule); need(line, 'This check is not on the list.', 404);
    const s = st(id);
    if (a.reason === null) { delete s.accepted[a.rule]; log(`Withdrew the reason for the ${line!.name} line`, id); return; }
    const reason = reasonOf(a.reason);
    s.accepted[a.rule] = reason;
    log(`Accepted the ${line!.name} line (${line!.result === 'flag' ? 'flagged' : 'check by hand'}): ${reason}`, id);
  },
  rejectVessel: (id, a) => {
    const t = tradeOf(id); need(t.status[3] === 'active', 'Step 3 is not open.');
    const s = st(id); const n = s.nominations.find((x) => x.id === a.nomination);
    need(n && n.status === 'pending', 'Only a vessel that is waiting for a decision can be marked as not accepted.');
    const reason = reasonOf(a.reason);
    Object.assign(n!, { status: 'notAccepted', decidedBy: me().name, decidedAt: nowStamp(), reason });
    s.accepted = {};
    log(`Marked ${valueOf(n!.fields, 'vesselName') || 'the vessel'} as not accepted: ${reason}. No email was sent.`, id);
  },
  acceptPortChange: (id, a) => {
    const s = st(id); const e = s.events.find((x) => x.id === a.event);
    need(e && e.kind === 'portChange', 'This update is not a port change.', 404);
    need(!e!.accepted, 'This port change is already accepted.');
    need(!s.closed, 'The voyage is closed.');
    const n = currentNom(id);
    const f = n?.fields.find((x) => x.key === 'dischargePort');
    const from = f?.value ?? '';
    if (f) { f.value = e!.port ?? f.value; f.edited = f.value !== f.original; }
    e!.accepted = true;
    log(`Accepted the change of discharge port from ${from || 'not recorded'} to ${e!.port ?? 'not recorded'}`, id, { field: 'Discharge port', from: from || null, to: e!.port ?? null });
  },
  closeVoyage: (id, a) => {
    const t = tradeOf(id); const s = st(id);
    need(t.status[3] === 'done', 'Approve the vessel before you close the voyage.');
    need(!s.closed, 'The voyage is already closed.');
    const reason = reasonOf(a.reason);
    s.closed = true;
    log(`Closed the voyage of ${currentNom(id) ? valueOf(currentNom(id)!.fields, 'vesselName') : 'the vessel'}: ${reason}`, id);
  },
};

// ---- Documents arriving for a trade (email link or manual upload) ------------------------------------

const TYPE_OF: Record<DocumentKind, MailType> = {
  trade_confirmation: 'tc', sales_contract: 'sc', vessel_nomination: 'vn', q88: 'q88', vessel_update: 'vu', lc_plan: 'plan', bank_quote: 'quote', insurance_policy: 'other', cost_statement: 'other', other: 'other',
};
const KIND_OF: Partial<Record<MailType, DocumentKind>> = { tc: 'trade_confirmation', sc: 'sales_contract', vn: 'vessel_nomination', q88: 'q88', vu: 'vessel_update', quote: 'bank_quote' };
const TYPE_NAME: Record<MailType, string> = {
  tc: 'Trade confirmation', sc: 'Sales contract', vn: 'Vessel nomination', vu: 'Vessel update', q88: 'Q88', plan: 'LC plan', quote: 'Funding quote', lc: 'LC issued', other: 'Not identified',
};
const STEP_OF: Partial<Record<MailType, StepNo>> = { tc: 1, sc: 2, vn: 3, q88: 3, vu: 3, quote: 4, lc: 5 };

/** What a demo extraction reads from a contract for a trade: the trade's own TC values. */
function contractFromTc(id: string): TcField[] {
  const s = st(id); const v = (k: string) => valueOf(s.tc, k);
  const t = tradeOf(id);
  return S.build('contract', [
    ['contractNo', '', 0], ['beneficiaryName', v('seller'), 93], ['beneficiaryAddress', '', 0], ['commodity', v('commodity'), 92], ['quality', v('quality'), 85],
    ['origin', v('origin'), 91], ['quantity', v('quantity') || `${t.qty} MT`, 95], ['tolerance', v('tolerance'), 90], ['price', v('price'), 94],
    ['parity', v('basis'), 88], ['payment', v('payment'), 90], ['loadPort', '', 0], ['dischargePort', v('destination'), 92],
    ['shipmentFrom', v('shipmentFrom'), 93], ['latestShipment', v('shipmentTo'), 93], ['arbitration', '', 0], ['law', '', 0],
  ]);
}

/** A contract reached the trade. A second contract never replaces the first: it waits as a revision (Q5). */
function receiveContract(id: string, fields: TcField[], d: StoredDoc) {
  const t = tradeOf(id); const s = st(id);
  s.docs.push(d);
  if (s.contract.length) {
    const values: Record<string, string> = {};
    for (const f of fields) if (f.value && f.value !== valueOf(s.contract, f.key)) values[f.key] = f.value;
    s.revision = { kind: 'contract', mailId: d.mailId ?? '', receivedAt: d.receivedAt, values };
    log(`A second contract arrived (${d.fileName}). It is held as a possible revision`, id);
    return;
  }
  s.contract = fields;
  t.contractStatus = 'received';
  const no = valueOf(fields, 'contractNo'); if (no) t.contractNo = no;
  log(`Contract received: ${d.fileName}`, id);
}

/** A nomination reached the trade. A substitute is a new nomination; the earlier one is kept (S3-D01). */
function addNomination(id: string, mail: Mail, q88Doc: string | null) {
  const s = st(id);
  const name = /\b(M[TV])\.?\s+([A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+)?)/.exec(mail.subject + ' ' + mail.body);
  for (const n of s.nominations) if (n.status === 'pending') n.status = 'substituted';
  const vessel = name ? `${name[1]} ${name[2].replace(/\b([A-Z])([A-Z]+)\b/g, (_, a: string, b: string) => a + b.toLowerCase())}` : '';
  const fields = S.build('q88', (['vesselName', 'imo', 'emailImo', 'flag', 'built', 'dwt', 'capacityCbm', 'capacityMt', 'classSociety', 'piClub', 'piExpiry', 'hmInsurer', 'hmExpiry', 'demurrage', 'dischargePort', 'contractRef', 'eta'] as const)
    .map((k) => [k, k === 'vesselName' ? vessel : '', k === 'vesselName' ? 85 : 0] as [string, string, number]));
  s.nominations.push({ id: nextId('nom'), receivedAt: nowStamp(), q88Doc, linkState: 'confirmed', status: 'pending', fields });
  s.accepted = {};
  s.events.push({ id: nextId('ev'), t: nowStamp(), from: mail.from, what: `Vessel nomination: ${vessel || 'vessel name not found'}`, kind: 'nomination', mailId: mail.id });
}

/** A Q88 reached the trade: it joins the latest nomination that has none. Its values are read as a proposal. */
function attachQ88(id: string, docId: string) {
  const n = [...st(id).nominations].reverse().find((x) => x.status === 'pending' && !x.q88Doc);
  need(n, 'No nomination on this trade is waiting for a Q88. The Q88 is linked to the trade, but not to a vessel.');
  n!.q88Doc = docId;
  const v = db.vessels.find((x) => x.name.toLowerCase() === valueOf(n!.fields, 'vesselName').toLowerCase());
  const read: Record<string, [string, number]> = v ? {
    imo: [v.imo, 96], flag: [v.flag, 94], built: [v.built ? String(v.built) : '', 93], dwt: [v.dwt ? v.dwt.toLocaleString('en-US') : '', 90],
    capacityCbm: [v.tankCbm ? v.tankCbm.toLocaleString('en-US') : '', 91], classSociety: [v.cls ?? '', 92], piClub: [v.pi ?? '', 90],
  } : {};
  for (const f of n!.fields) {
    const r = read[f.key];
    if (r && r[0] && !f.value) Object.assign(f, { value: r[0], original: r[0], confidence: r[1], found: true, checked: false });
  }
  log(`Q88 added to the nomination of ${valueOf(n!.fields, 'vesselName') || 'the vessel'}`, id);
}

/** Applies what an email or upload brings to a trade. */
function attach(id: string, mail: Mail, d: StoredDoc | null) {
  const s = st(id);
  const doc = d ?? (mail.file ? { id: mail.fileId ?? nextId('att'), kind: KIND_OF[mail.type] ?? 'other', fileName: mail.file, source: 'pdf', scanned: !!mail.scanned, extraction: 'read', receivedAt: nowStamp(), mailId: mail.id } satisfies StoredDoc : null);
  if (mail.type === 'sc') receiveContract(id, S.mailContracts[mail.id] ? structuredClone(S.mailContracts[mail.id]) : contractFromTc(id), doc ?? { id: nextId('att'), kind: 'sales_contract', fileName: mail.subject, source: 'body', scanned: false, extraction: 'read', receivedAt: nowStamp(), mailId: mail.id });
  else if (mail.type === 'vn') { if (doc) s.docs.push(doc); addNomination(id, mail, null); }
  else if (mail.type === 'q88') { need(doc, 'This email has no Q88 file attached.'); s.docs.push(doc!); attachQ88(id, doc!.id); }
  else if (mail.type === 'vu') {
    const e = S.mailEvents[mail.id];
    s.events.push({ id: nextId('ev'), mailId: mail.id, ...(e ?? { t: nowStamp(), from: mail.from, what: mail.subject, kind: 'other' }) });
  } else if (doc) s.docs.push(doc);
}

// ---- Mailbox --------------------------------------------------------------------------------

/** PATCH /mails/{id}. */
export function updateMail(id: string, patch: MailPatch): Mail {
  const mail = db.mails.find((m) => m.id === id);
  need(mail, 'Email not found.', 404);
  need(mail!.box === 'in', 'An email sent by the system cannot be changed.');
  const m = mail!; const ref = () => m.trade ?? 'Mailbox';
  if (patch.type && patch.type !== m.type) {
    log(`Changed the type of the email "${m.subject}" from ${TYPE_NAME[m.type]} to ${TYPE_NAME[patch.type]}`, ref(), { field: 'Email type', from: TYPE_NAME[m.type], to: TYPE_NAME[patch.type] });
    m.type = patch.type;
    if (!m.trade && m.type !== 'other') m.unlinkedReason = 'The type was set by hand. Choose the trade this email belongs to.';
  }
  if (patch.notRelevant != null && patch.notRelevant !== !!m.notRelevant) {
    m.notRelevant = patch.notRelevant; m.state = patch.notRelevant ? 'done' : 'new';
    log(patch.notRelevant ? `Marked the email "${m.subject}" as not relevant` : `Marked the email "${m.subject}" as relevant again`, ref());
  }
  if (patch.confirmLink) {
    need(m.trade && m.linkState === 'auto', 'There is no proposed link to confirm on this email.');
    m.linkState = 'confirmed';
    log(`Confirmed the link of the email "${m.subject}" to ${m.trade}`, m.trade!);
  }
  if (patch.trade !== undefined) {
    if (patch.trade === null) {
      need(m.trade, 'This email is not linked to a trade.');
      log(`Unlinked the email "${m.subject}" from ${m.trade}`, m.trade!);
      Object.assign(m, { trade: null, step: null, linkState: 'none', unlinkedReason: `Unlinked by ${me().name}. Choose the trade this email belongs to.` });
    } else {
      const t = tradeOf(patch.trade);
      need(m.type !== 'other', 'Set the email type first, so the system knows what to add to the trade.', 400);
      if (m.trade !== t.id) attach(t.id, m, null);
      Object.assign(m, { trade: t.id, step: STEP_OF[m.type] ?? null, linkState: 'confirmed', candidates: undefined, unlinkedReason: null, notRelevant: false });
      log(`Linked the email "${m.subject}" to ${t.id}`, t.id);
    }
  }
  m.unread = false;
  return m;
}

/** POST /uploads. With no trade, a sales contract starts a contract-only trade (D12, D13). */
export function upload(fileName: string, kind: DocumentKind, trade?: string): Mail {
  need(fileName.trim(), 'Choose a file to upload.', 400);
  const who = me();
  const type = TYPE_OF[kind];
  const mail: Mail = {
    id: nextId('eml'), box: 'in', from: '', name: `Uploaded by ${who.name}`, subject: fileName, type, confidence: 100, time: nowStamp(),
    trade: null, step: null, state: 'done', unread: false, body: `This file was uploaded by hand by ${who.name}.`, file: fileName, size: null, scanned: false,
    fileId: nextId('att'), linkState: 'none', files: [],
  };
  mail.files = [{ file: fileName, size: null, fileId: mail.fileId! }];
  const d: StoredDoc = { id: mail.fileId!, kind, fileName, source: 'upload', scanned: false, extraction: 'read', receivedAt: nowStamp(), mailId: mail.id };
  let tradeId = trade;
  if (!tradeId && kind === 'sales_contract') {
    const n = Math.max(440, ...db.trades.map((t) => Number(t.id.replace(/\D/g, '')) || 0)) + 1;
    tradeId = `T-${n}`;
    const fields = S.uploadedContract(fileName);
    const v = (k: string) => valueOf(fields, k);
    db.trades.push({
      id: tradeId, tc: 'No TC (contract only)', supplier: 'corvina', broker: 'No broker', brokerEmail: '', commodity: 'sfo',
      qty: numberIn(v('quantity')) ?? 0, tol: Math.abs(numberIn(v('tolerance')) ?? 0), price: numberIn(v('price')) ?? 0, origin: v('origin'), basis: v('parity'),
      shipment: `${v('shipmentFrom')} to ${v('latestShipment')}`, payment: v('payment'), contractNo: v('contractNo') || null, port: 'krishnapatnam',
      received: TODAY(), receivedAt: nowStamp(), contractStatus: 'received', owner: who.name, current: 2, status: { 1: 'skipped', 2: 'active' },
      doneNotes: { 1: 'No trade confirmation. The contract was uploaded by hand.' }, manual: true,
    });
    store[tradeId] = { ...blank(), noTc: true, contract: fields, docs: [d] };
    log(`Uploaded the contract ${fileName} by hand. Started contract-only trade ${tradeId}`, tradeId);
  } else if (tradeId) {
    tradeOf(tradeId);
    if (kind === 'sales_contract') receiveContract(tradeId, contractFromTc(tradeId), d);
    else if (kind === 'q88') { attachQ88(tradeId, d.id); st(tradeId).docs.push(d); }
    else if (kind === 'vessel_nomination') { st(tradeId).docs.push(d); addNomination(tradeId, mail, null); }
    else if (kind === 'vessel_update') { st(tradeId).docs.push(d); st(tradeId).events.push({ id: nextId('ev'), t: nowStamp(), from: who.name, what: `Vessel update uploaded by hand: ${fileName}`, kind: 'other', mailId: mail.id }); }
    else st(tradeId).docs.push(d);
    log(`Uploaded ${fileName} by hand`, tradeId);
  } else if (kind === 'lc_plan') {
    mail.linkState = 'auto'; log(`Uploaded the LC plan ${fileName}`, 'LC plan');
  } else {
    mail.state = 'new'; mail.unlinkedReason = 'Uploaded by hand without a trade. Choose the trade this file belongs to.';
    log(`Uploaded ${fileName} by hand, not linked to a trade`, 'Mailbox');
  }
  if (tradeId) Object.assign(mail, { trade: tradeId, step: STEP_OF[type] ?? null, linkState: 'confirmed' });
  db.mails.unshift(mail);
  return mail;
}

// ---- For MIS and step 5 -----------------------------------------------------------------------

/** For MIS: extracted and edited field counts per document type and supplier. */
export function fieldStats(): { doc: FieldDoc; supplier: Id; extracted: number; edited: number }[] {
  const out: { doc: FieldDoc; supplier: Id; extracted: number; edited: number }[] = [];
  for (const [id, s] of Object.entries(store)) {
    const t = find.trade(id); if (!t) continue;
    const add = (doc: FieldDoc, f: TcField[]) => { if (f.length) out.push({ doc, supplier: t.supplier, extracted: f.filter((x) => x.found).length, edited: f.filter((x) => x.edited).length }); };
    add('tc', s.tc); add('contract', s.contract);
    s.nominations.filter((n) => n.q88Doc).forEach((n) => add('q88', n.fields));
  }
  return out;
}
/** For MIS: the sum of discharge events linked to the trade, or null when there are none (Q-S6-F08-1). */
export function dischargedMt(id: string): number | null {
  const ev = st(id).events.filter((e) => e.kind === 'discharge' && e.qtyMt != null);
  return ev.length ? Math.round(ev.reduce((a, e) => a + (e.qtyMt ?? 0), 0) * 1000) / 1000 : null;
}
/** For MIS: the vessel ETD or first load date, used for on time and delayed (Q15). */
export function vesselEtd(id: string): string | null {
  const e = sortedEvents(id).find((x) => x.kind === 'etd' || x.kind === 'loading');
  return e ? /\d{1,2} [A-Z][a-z]{2} \d{4}/.exec(e.what)?.[0] ?? e.t.slice(0, 11) : null;
}
/** For step 5: the confirmed contract values by CONTRACT_KEYS key; null when the contract does not state one. */
export function contractTerms(id: string): Partial<Record<ContractKey, string | null>> {
  const s = st(id);
  if (!s.contract.length) return {};
  return Object.fromEntries((Object.keys(CONTRACT_KEYS) as ContractKey[]).map((k) => [k, s.noTc && s.lines[k] === 'rejected' ? null : valueOf(s.contract, k) || null]));
}
/** For step 5: the approved nomination's vessel name and IMO number (Q-S5-A04-2), or null. */
export function approvedVessel(id: string): { name: string; imo: string | null } | null {
  if (find.trade(id)?.status[3] !== 'done') return null;
  // The newest approved one: an earlier vessel may have been approved and then replaced.
  const n = [...st(id).nominations].reverse().find((x) => x.status === 'approved');
  return n ? { name: valueOf(n.fields, 'vesselName'), imo: valueOf(n.fields, 'imo') || null } : null;
}
/** For MIS: number of TC and contract differences on the trade. */
export function varianceCount(id: string): number {
  return compare(id).filter((r) => r.kind === 'var' || r.kind === 'new').length;
}
