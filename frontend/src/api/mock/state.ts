// Purpose: the mock adapter's in-memory database and the read models built from it.
// Scope: demo only. Lives for the browser session; a reload resets it.
import { NEXT_ACTION, swiftFields, vesselChecks } from '../domain';
import type { AuditEntry, Pack, StepNo, SwiftField, Trade, TradeDetail } from '../types';
import * as M from './seedMasters';
import * as S from './seedTrades';
import * as X from './seedMails';

const clone = <T,>(v: T): T => structuredClone(v);

export const db = {
  me: clone(M.me), mailbox: clone(M.mailbox), suppliers: clone(M.suppliers), banks: clone(M.banks),
  commodities: clone(M.commodities), ports: clone(M.ports), vessels: clone(M.vessels), rules: clone(M.rules),
  users: clone(M.users), roleMatrix: clone(M.roleMatrix), templates: clone(M.templates), audit: clone(M.audit),
  reports: clone(M.reports), trades: clone(S.trades), tcFields: clone(S.tcFields), compare: clone(S.compare),
  manualLines: clone(S.manualLines), vesselEmails: clone(S.vesselEmails), financing: clone(S.financing),
  mails: clone(X.mails), lcs: clone(X.lcs),
  packs: { 'T-208': ['ubi', 'ib', 'cbi'].map((bank) => ({ bank, state: 'draft', edits: {} })) } as Record<string, Pack[]>,
  accepted: {} as Record<string, Record<string, boolean>>,
  q88Pending: { 'T-208': ['Vetting approval', 'ExxonMobil, valid until 30 Sep 2026'], 'T-223': ['Vetting approval', 'Shell, valid until 12 Jan 2027'] } as Record<string, [string, string] | undefined>,
};

export const find = {
  trade: (id: string) => db.trades.find((t) => t.id === id),
  supplier: (id: string) => db.suppliers.find((s) => s.id === id)!,
  bank: (id: string) => db.banks.find((b) => b.id === id)!,
  port: (id: string) => db.ports.find((p) => p.id === id)!,
  commodity: (id: string) => db.commodities.find((c) => c.id === id)!,
  vessel: (imo?: string) => db.vessels.find((v) => v.imo === imo),
};

export function nowStamp() {
  const d = new Date();
  return `17 Dec 2026 ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
}

export function log(what: string, ref: string) {
  db.audit.unshift({ t: nowStamp(), who: db.me.name, what, ref } satisfies AuditEntry);
}

/** The list-level read model: adds the next action and whether it waits on the user. */
export function toTrade(t: (typeof db.trades)[number]): Trade {
  const st = t.status[t.current];
  const next = st === 'waiting' ? 'Waiting for the counter-signed trade confirmation' : t.status[5] === 'done' ? 'All LCs issued' : NEXT_ACTION[t.current];
  return { ...clone(t), next, needsMe: st === 'active' };
}

function genFields(t: (typeof db.trades)[number]) {
  const s = find.supplier(t.supplier);
  const f = (group: string, key: string, value: string, confidence: number) => ({ group, key, value, original: value, confidence, edited: false, checked: confidence >= 90 });
  return [f('Reference', 'Contract no', t.tc, 96), f('Reference', 'Trade date', t.received, 98), f('Parties', 'Seller', s.name, 97), f('Parties', 'Buyer', 'Emami Agrotech Ltd', 99),
    f('Parties', 'Broker', t.broker, 93), f('Commercial', 'Commodity', find.commodity(t.commodity).name, 95), f('Commercial', 'Quantity', `${t.qty.toLocaleString('en-US')} MT (+/- ${t.tol}% seller option)`, 97),
    f('Commercial', 'Origin', t.origin, 92), f('Commercial', 'Basis', t.basis, 95), f('Commercial', 'Price', `USD ${t.price.toLocaleString('en-US')}.00 per MT`, 97),
    f('Commercial', 'Payment', t.payment, 94), f('Commercial', 'Shipment', t.shipment, 95)];
}

export function ensureStepData(id: string) {
  const t = find.trade(id)!;
  db.tcFields[id] ??= genFields(t);
  db.compare[id] ??= [
    { field: 'Seller', tc: find.supplier(t.supplier).name, contract: find.supplier(t.supplier).name, kind: 'match' },
    { field: 'Quantity', tc: `${t.qty.toLocaleString('en-US')} MT`, contract: `${t.qty.toLocaleString('en-US')} metric tonnes`, kind: 'match' },
    { field: 'Payment', tc: t.payment, contract: t.payment, kind: 'match' },
  ];
  db.accepted[id] ??= t.status[3] === 'done' ? { age: true, draft: true } : {};
  return t;
}

export function swiftFor(id: string, bankId: string): SwiftField[] {
  const t = find.trade(id)!;
  const fin = db.financing[id];
  const pack = db.packs[id]?.find((p) => p.bank === bankId);
  const base = swiftFields({ t: toTrade(t), bank: find.bank(bankId), fin, supplier: find.supplier(t.supplier), port: find.port(t.port),
    commodity: find.commodity(t.commodity), confirmBank: fin.confirm ? find.bank(fin.confirm.bank) : undefined });
  return base.map((f, i) => (pack?.edits[i] != null ? { ...f, value: pack.edits[i], edited: true } : f));
}

export function toDetail(id: string): TradeDetail {
  const t = ensureStepData(id);
  const v = find.vessel(t.vessel);
  const why = (field: string) => S.varNotes[`${id} ${field}`] ?? S.varNotes[field];
  return {
    ...toTrade(t),
    tcFields: clone(db.tcFields[id]),
    compare: db.compare[id].map((r) => ({ ...r, why: r.kind === 'var' ? why(r.field) : undefined })),
    manualLines: clone(db.manualLines[id] ?? []),
    checks: v ? vesselChecks(toTrade(t), v, find.port(t.port), db.rules) : [],
    accepted: clone(db.accepted[id]),
    vesselEmails: clone(db.vesselEmails[id] ?? []),
    newQ88Item: db.q88Pending[id],
    financing: clone(db.financing[id]),
    packs: clone(db.packs[id] ?? []),
    log: db.audit.filter((a) => a.ref === id),
  };
}

export function advance(id: string, step: StepNo, msg: string) {
  const t = find.trade(id)!;
  t.status[step] = 'done';
  t.doneNotes[step] = `${msg}, 17 Dec 2026`;
  if (step < 5) { t.status[(step + 1) as StepNo] = 'active'; t.current = (step + 1) as StepNo; }
  log(msg, id);
}
