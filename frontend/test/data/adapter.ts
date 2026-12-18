// Purpose: the mock implementation of Api. Adds a short delay so loading states show as they
// will with the real backend, and returns copies so screens never mutate the store directly.
// Demo only: demoSignInAs switches the signed-in user, to show roles and two-person approvals.
import { ApiError, type Api, type MasterKind, type MasterRow } from '@/api/contract';
import { todayIso } from '@/lib/clock';
import type { Lc } from '@/api/types';
import { applyAction } from './actions';
import { mayChangeMail } from '@/api/domain';
import { updateMail, upload } from './area123';
import { plan, planAction, planColumns, planLine } from './area4';
import { removeBankTemplate, uploadBankTemplate } from './area5';
import { mis, saveSchedule } from './mis';
import { canEdit, db, find, log, me, nowStamp, toDetail, toTrade } from './state';

const wait = (ms = 220) => new Promise((r) => setTimeout(r, ms));
async function ok<T>(fn: () => T, ms?: number): Promise<T> { await wait(ms); return structuredClone(fn()); }
const masterKey = (row: MasterRow) => ('imo' in row ? row.imo : row.id);
/** The id of a new master record, made from its name: lower case, digits and hyphens, and not yet in the list. */
function newMasterId(name: string, list: MasterRow[]): string {
  const base = name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'record';
  let id = base;
  for (let n = 2; list.some((x) => masterKey(x) === id); n++) id = `${base}-${n}`;
  return id;
}
const need = (area: Parameters<typeof canEdit>[0]) => { if (!canEdit(area)) throw new ApiError('Your role can view this but not change it.', 403); };
const file = (name: string) => ({ fileName: name, url: 'javascript:void(0)' });
const stamp = () => todayIso();

/** Funding codes and confirmation costs only for users who may view financing (Q-S6-A06-1). */
const maskLc = (l: Lc): Lc => (me().access.financing === 'none' ? { ...l, fundingCode: null, confPct: null } : l);

export const api: Api = {
  me: () => ok(me, 60),
  mailboxSettings: () => ok(() => db.mailbox),
  masters: () => ok(() => ({ suppliers: db.suppliers, banks: db.banks, commodities: db.commodities, ports: db.ports, vessels: db.vessels })),
  rules: () => ok(() => db.rules.filter((r) => r.limit !== undefined)),
  lists: () => ok(() => db.lists),
  company: () => ok(() => db.company),
  users: () => ok(() => { if (me().access.admin !== 'edit') throw new ApiError('Only an administrator can see the user list.', 403); return db.users; }),
  roleMatrix: () => ok(() => db.roleMatrix),
  templates: () => ok(() => db.templates),
  audit: () => ok(() => { if (me().access.admin === 'none') throw new ApiError('Only the Audit team and administrators can see the audit log.', 403); return db.audit; }),
  reports: () => ok(() => db.reports),
  trades: () => ok(() => db.trades.map(toTrade)),
  trade: (id) => ok(() => { if (!find.trade(id)) throw new ApiError('Trade not found.', 404); return toDetail(id); }),
  mails: () => ok(() => db.mails),
  lcs: () => ok(() => db.lcs.map(maskLc)),
  mis: (f) => ok(() => mis(f), 350),

  plan: () => ok(plan),
  planLine: (id) => ok(() => planLine(id)),
  planColumns: (v) => ok(() => planColumns(v)),
  planAction: (a) => ok(() => planAction(a), 260),

  tradeAction: (id, action) => ok(() => { applyAction(id, action); return toDetail(id); }, 260),
  processMails: (ids) => ok(() => {
    need('mailbox');
    db.mails.forEach((m) => { if (ids.includes(m.id)) { m.state = 'done'; m.unread = false; } });
    log(`Processed ${ids.length} emails`, 'Mailbox');
    return { processed: ids.length };
  }, 500),
  updateMail: (id, patch) => ok(() => { const m = db.mails.find((x) => x.id === id); if (!m || !mayChangeMail(m.type, me().access)) need('mailbox'); return updateMail(id, patch); }),
  upload: (f, kind, trade) => ok(() => { need('mailbox'); return upload(f.name, kind, trade); }, 700),
  syncMailbox: () => ok(() => { db.mailbox.lastSync = nowStamp().slice(-5); return db.mailbox; }, 700),
  saveMaster: (kind: MasterKind, row: MasterRow) => ok(() => {
    need('admin');
    const list = db[kind] as MasterRow[];
    if (!('imo' in row) && (!row.id || row.id === 'new')) row = { ...row, id: newMasterId(row.name, list) } as MasterRow;
    const i = list.findIndex((x) => masterKey(x) === masterKey(row));
    // Bank templates change only through their own upload and remove calls; a saved row never overwrites them.
    if (kind === 'banks' && i >= 0) row = { ...row, templates: (list[i] as typeof row & { templates: unknown }).templates } as MasterRow;
    if (i >= 0) list[i] = row; else list.push(row);
    log(`${i >= 0 ? 'Changed' : 'Added'} ${kind.slice(0, -1)}: ${'name' in row ? row.name : masterKey(row)}`, 'Admin');
    return row;
  }),
  uploadBankTemplate: (bank, f, kind, name, replaces) => ok(() => { need('admin'); return uploadBankTemplate(bank, f.name, kind, name, replaces); }, 600),
  removeBankTemplate: (bank, t) => ok(() => { need('admin'); return removeBankTemplate(bank, t); }),
  saveRule: (rule) => ok(() => {
    need('admin');
    const i = db.rules.findIndex((r) => r.id === rule.id); db.rules[i] = { ...rule, limit: rule.on ? rule.limit : null };
    log(`${rule.name} limit: ${db.rules[i].limit ?? 'not set'}`, 'Admin'); return db.rules[i];
  }),
  saveLists: (l) => ok(() => { need('admin'); db.lists = l; log('Changed admin lists', 'Admin'); return db.lists; }),
  saveCompany: (c) => ok(() => { need('admin'); db.company = { ...db.company, ...c }; log('Changed the company settings', 'Admin'); return db.company; }),
  saveTemplate: (t) => ok(() => { need('admin'); const i = db.templates.findIndex((x) => x.id === t.id); db.templates[i] = t; log(`Changed email template: ${t.name}`, 'Admin'); return t; }),
  saveUser: (u) => ok(() => {
    need('admin');
    if (!/^[^@\s]+@emamiagrotech\.(com|example)$/i.test(u.email)) throw new ApiError('Use an Emami Agrotech work email address. Sign-in is through Microsoft 365.', 400);
    const i = db.users.findIndex((x) => x.id === u.id);
    if (i >= 0) db.users[i] = u; else db.users.push(u);
    log(`${i >= 0 ? 'Changed' : 'Added'} user ${u.email}`, 'Admin'); return u;
  }),
  saveThresholds: (t) => ok(() => {
    need('admin');
    if (t.medium >= t.high) throw new ApiError('The medium threshold must be lower than the high threshold.', 400);
    db.mailbox.thresholds = t; log(`Changed confidence thresholds to ${t.high} and ${t.medium}`, 'Admin'); return db.mailbox;
  }),
  downloadReport: (id) => ok(() => { log(`Exported ${id} to Excel`, 'MIS'); return file(`${id}_${stamp()}.xlsx`); }, 600),
  saveReportSchedule: (id, s) => ok(() => { need('admin'); return saveSchedule(id, s); }),
  signOut: () => ok(() => undefined),
  exportView: (view, filters) => ok(() => { log(`Exported ${view} view to Excel`, (filters?.trade as string | undefined) || ({ audit: 'Admin', lcs: 'LC register', trades: 'Trades' } as Record<string, string>)[view] || 'MIS'); return file(`${view}_${stamp()}.xlsx`); }, 500),
};

/** Signs in as another test user. */
export function signInAs(userId: string) {
  if (!find.user(userId)) throw new ApiError('Unknown user.', 404);
  db.meId = userId;
}
export const testUsers = () => db.users.filter((u) => u.active).map((u) => ({ id: u.id, name: u.name, role: u.role }));
