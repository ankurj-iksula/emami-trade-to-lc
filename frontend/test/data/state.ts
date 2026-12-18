// Purpose: the mock adapter's shared in-memory database, the signed-in demo user and the read
// models built from it. Step data lives in the area modules:
//   area123.ts  steps 1 to 3 and the mailbox   (store, detail123, h123)
//   area4.ts    LC plan and step 4             (store, plan, detail4, h4)
//   area5.ts    step 5 LC applications         (store, detail5, h5)
//   mis.ts      MIS views and report schedules
// Scope: demo only. Lives for the browser session; a reload resets it.
import type { TradeAction } from '@/api/contract';
import { clock } from '@/lib/clock';
import { NEXT_ACTION } from '@/api/domain';
import type { Access, Area, AuditEntry, Me, StepNo, Trade, TradeDetail } from '@/api/types';
import { detail123 } from './area123';
import { detail4 } from './area4';
import { detail5, lcNeedsMe } from './area5';
import * as M from './seedMasters';
import * as S from './seedTrades';
import * as X from './seedMails';
import * as L from './seedLcs';

const clone = <T,>(v: T): T => structuredClone(v);

export const db = {
  meId: M.meId, mailbox: clone(M.mailbox), lists: clone(M.lists), company: clone(M.company), suppliers: clone(M.suppliers), banks: clone(M.banks),
  commodities: clone(M.commodities), ports: clone(M.ports), vessels: clone(M.vessels), rules: clone(M.rules),
  users: clone(M.users), roleMatrix: clone(M.roleMatrix), templates: clone(M.templates), audit: clone(M.audit),
  reports: clone(M.reports), trades: clone(S.trades), mails: clone(X.mails), lcs: clone(L.lcs),
};

export const find = {
  trade: (id: string) => db.trades.find((t) => t.id === id),
  supplier: (id: string) => db.suppliers.find((s) => s.id === id)!,
  bank: (id: string) => db.banks.find((b) => b.id === id)!,
  port: (id: string) => db.ports.find((p) => p.id === id)!,
  commodity: (id: string) => db.commodities.find((c) => c.id === id)!,
  vessel: (imo?: string | null) => db.vessels.find((v) => v.imo === imo),
  user: (id: string) => db.users.find((u) => u.id === id),
};

/** The signed-in demo user, with access worked out from the role matrix (Q14). */
export function me(): Me {
  const u = find.user(db.meId) ?? db.users[0];
  const col = db.roleMatrix.roles.indexOf(u.role);
  const access = Object.fromEntries(db.roleMatrix.areas.map((a) => [a.key, (col >= 0 ? a.access[col] : 'none') as Access])) as Record<Area, Access>;
  const initials = u.name.split(' ').map((w) => w[0]).join('').slice(0, 2).toUpperCase();
  return { id: u.id, name: u.name, role: u.role, title: u.title, initials, isAdmin: access.admin === 'edit', access };
}
/** The access area that owns each step. */
export const STEP_AREA: Record<StepNo, Area> = { 1: 'trade', 2: 'trade', 3: 'vessel', 4: 'financing', 5: 'lc' };
export const canEdit = (area: Area) => me().access[area] === 'edit';

export function nowStamp() {
  const d = clock();
  return `26 Aug 2025 ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
}

/** Writes one audit line as the signed-in user. A field edit passes field, from and to. */
export function log(what: string, ref: string, edit?: Pick<AuditEntry, 'field' | 'from' | 'to'>, who = me().name) {
  db.audit.unshift({ t: nowStamp(), who, what, ref, ...edit } satisfies AuditEntry);
}

type StoredTrade = (typeof db.trades)[number];
/** The list-level read model: adds the next action and whether it waits on this user's role. */
export function toTrade(t: StoredTrade): Trade {
  const st = t.status[t.current];
  const next = st === 'waiting' ? 'Waiting for the counter-signed trade confirmation' : t.status[5] === 'done' ? 'All LCs issued' : NEXT_ACTION[t.current];
  return { ...clone(t), next, needsMe: st === 'active' && canEdit(STEP_AREA[t.current]) && (t.current !== 5 || lcNeedsMe(t.id)) };
}

export function toDetail(id: string): TradeDetail {
  const t = find.trade(id)!;
  return { ...toTrade(t), ...detail123(id), ...detail4(id), ...detail5(id), log: db.audit.filter((a) => a.ref === id) };
}

/** Marks a step done and opens the next one. */
export function advance(id: string, step: StepNo, msg: string) {
  const t = find.trade(id)!;
  t.status[step] = 'done';
  t.doneNotes[step] = `${msg}, ${nowStamp().slice(0, 11)}`;
  if (step < 5) { t.status[(step + 1) as StepNo] = 'active'; t.current = (step + 1) as StepNo; }
  log(msg, id);
}

/** One handler per TradeAction type. Area modules export the handlers for their own actions. */
export type Handler<K extends TradeAction['type']> = (id: string, a: Extract<TradeAction, { type: K }>) => void;
export type Handlers = { [K in TradeAction['type']]: Handler<K> };
