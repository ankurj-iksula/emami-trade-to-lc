// Purpose: the mock implementation of Api. Adds a short delay so loading states show as they
// will with the real backend, and returns copies so screens never mutate the store directly.
import { ApiError, type Api, type MasterKind, type MasterRow } from '../contract';
import { applyAction } from './actions';
import { db, log, nowStamp, toDetail, toTrade } from './state';

const wait = (ms = 220) => new Promise((r) => setTimeout(r, ms));
async function ok<T>(fn: () => T, ms?: number): Promise<T> { await wait(ms); return structuredClone(fn()); }

const masterKey = (row: MasterRow) => ('imo' in row ? row.imo : row.id);

export const mockApi: Api = {
  me: () => ok(() => db.me, 60),
  mailboxSettings: () => ok(() => db.mailbox),
  masters: () => ok(() => ({ suppliers: db.suppliers, banks: db.banks, commodities: db.commodities, ports: db.ports, vessels: db.vessels })),
  rules: () => ok(() => db.rules),
  users: () => ok(() => db.users),
  roleMatrix: () => ok(() => db.roleMatrix),
  templates: () => ok(() => db.templates),
  audit: () => ok(() => db.audit),
  reports: () => ok(() => db.reports),
  trades: () => ok(() => db.trades.map(toTrade)),
  trade: (id) => ok(() => { if (!db.trades.some((t) => t.id === id)) throw new ApiError('Trade not found.', 404); return toDetail(id); }),
  mails: () => ok(() => db.mails),
  lcs: () => ok(() => db.lcs),

  tradeAction: (id, action) => ok(() => { applyAction(id, action); return toDetail(id); }, 260),
  processMails: (ids) => ok(() => {
    db.mails.forEach((m) => { if (ids.includes(m.id)) { m.state = 'done'; m.unread = false; } });
    log(`Processed ${ids.length} emails`, 'Mailbox');
    return { processed: ids.length };
  }, 500),
  syncMailbox: () => ok(() => { db.mailbox.lastSync = nowStamp().slice(-5); return db.mailbox; }, 700),
  saveMaster: (kind: MasterKind, row: MasterRow) => ok(() => {
    const list = db[kind] as MasterRow[];
    const i = list.findIndex((x) => masterKey(x) === masterKey(row));
    if (i >= 0) list[i] = row; else list.push(row);
    log(`${i >= 0 ? 'Changed' : 'Added'} ${kind.slice(0, -1)}: ${'name' in row ? row.name : masterKey(row)}`, 'Admin');
    return row;
  }),
  saveRule: (rule) => ok(() => {
    const i = db.rules.findIndex((r) => r.id === rule.id); db.rules[i] = rule;
    log(`Changed rule: ${rule.name}${rule.on ? '' : ' (switched off)'}`, 'Admin'); return rule;
  }),
  saveTemplate: (t) => ok(() => { const i = db.templates.findIndex((x) => x.id === t.id); db.templates[i] = t; log(`Changed email template: ${t.name}`, 'Admin'); return t; }),
  saveUser: (u) => ok(() => {
    if (!/^[^@\s]+@emamiagrotech\.com$/i.test(u.email)) throw new ApiError('Use an @emamiagrotech.example address. Sign-in is through Microsoft 365.', 400);
    const i = db.users.findIndex((x) => x.id === u.id);
    if (i >= 0) db.users[i] = u; else db.users.push(u);
    log(`${i >= 0 ? 'Changed' : 'Invited'} user ${u.email}`, 'Admin'); return u;
  }),
  setAccess: (area, role, access) => ok(() => {
    db.roleMatrix.areas[area].access[role] = access;
    log(`Changed access: ${db.roleMatrix.roles[role]} on ${db.roleMatrix.areas[area].area} to ${access}`, 'Admin');
    return db.roleMatrix;
  }),
  saveThresholds: (t) => ok(() => {
    if (t.medium >= t.high) throw new ApiError('The medium threshold must be lower than the high threshold.', 400);
    db.mailbox.thresholds = t; log(`Changed confidence thresholds to ${t.high} and ${t.medium}`, 'Admin'); return db.mailbox;
  }),
  downloadReport: (id) => ok(() => { log(`Exported ${id} to Excel`, 'MIS'); return { fileName: `${id}_${new Date().toISOString().slice(0, 10)}.xlsx` }; }, 600),
};
