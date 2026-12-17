// Purpose: the live implementation of Api against the Django REST backend under /api.
// Security: the session cookie from Entra ID sign-in is sent with every call; unsafe methods
// send Django's CSRF token from the csrftoken cookie. No token is stored in the browser.
// Errors: 401 sends the user to /api/auth/login and back; 403 and other non-2xx answers raise
// ApiError with the server's message. Lists the screens loop over are never null.
import { ApiError, type Api } from './contract';
import type { Access, Area, Financing, Mail, Masters, Me, Pack, Report, Supplier, Trade, TradeDetail, Vessel } from './types';

function csrf() {
  return decodeURIComponent(document.cookie.split('; ').find((c) => c.startsWith('csrftoken='))?.split('=')[1] ?? '');
}

/** DRF answers with {detail} or with field errors {field: [messages]}; show the first sentence. */
function errorText(data: unknown): string {
  const d = data as Record<string, unknown>;
  if (typeof d?.detail === 'string') return d.detail;
  const first = d && Object.values(d).flat().find((x) => typeof x === 'string');
  return typeof first === 'string' ? first : 'The server could not complete this request. Please try again.';
}

async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  const form = body instanceof FormData;
  const res = await fetch('/api' + path, {
    method, credentials: 'same-origin',
    headers: { Accept: 'application/json', ...(body !== undefined && !form ? { 'Content-Type': 'application/json' } : {}), ...(method !== 'GET' ? { 'X-CSRFToken': csrf() } : {}) },
    body: body === undefined ? undefined : form ? body : JSON.stringify(body),
  });
  if (res.status === 401) { window.location.assign('/api/auth/login?next=' + encodeURIComponent(location.pathname + location.search)); throw new ApiError('Your session ended. Signing you in again.', 401); }
  if (res.status === 403) throw new ApiError(errorText(await res.json().catch(() => ({}))) || 'You do not have access to do this.', 403);
  if (!res.ok) throw new ApiError(errorText(await res.json().catch(() => ({}))), res.status);
  return res.status === 204 ? (undefined as T) : res.json();
}

const get = <T,>(p: string) => call<T>('GET', p);
const post = <T,>(p: string, b?: unknown) => call<T>('POST', p, b ?? {});
const put = <T,>(p: string, b: unknown) => call<T>('PUT', p, b);
const patch = <T,>(p: string, b: unknown) => call<T>('PATCH', p, b);
const del = <T,>(p: string) => call<T>('DELETE', p);
const enc = encodeURIComponent;
const query = (f: object) => {
  const q = new URLSearchParams(Object.entries(f).filter(([, v]) => v != null && v !== '') as [string, string][]).toString();
  return q ? '?' + q : '';
};

// ---- Normalizers: lists and maps the screens loop over are never null ----
const arr = <T,>(x: T[] | null | undefined): T[] => x ?? [];
const obj = <T extends object>(x: T | null | undefined): T => x ?? ({} as T);
const vessel = (v: Vessel): Vessel => ({ ...v, last3: arr(v.last3), extra: arr(v.extra) });
// The server keeps no short names: the full name stands in, so no label is ever empty.
const supplier = (s: Supplier): Supplier => ({ ...s, short: s.short || s.name, banks: arr(s.banks), clauses: arr(s.clauses) });
const masters = (m: Masters): Masters => ({
  suppliers: arr(m.suppliers).map(supplier), banks: arr(m.banks).map((b) => ({ ...b, short: b.short || b.name, templates: arr(b.templates) })),
  commodities: arr(m.commodities), ports: arr(m.ports), vessels: arr(m.vessels).map(vessel),
});
const trade = <T extends Trade>(t: T): T => ({ ...t, status: obj(t.status), doneNotes: obj(t.doneNotes) });
const financing = (f: Financing | null | undefined): Financing | null => (f ? {
  ...f, banks: arr(f.banks), alloc: obj(f.alloc), rfq: obj(f.rfq), rfqSentAt: obj(f.rfqSentAt), rfqMail: obj(f.rfqMail),
  quotes: Object.fromEntries(Object.entries(obj(f.quotes)).map(([k, q]) => [k, q ? { ...q, edits: obj(q.edits) } : null])),
} : null);
const pack = (p: Pack): Pack => ({ ...p, edits: obj(p.edits), docs: arr(p.docs).map((d) => ({ ...d, enclosures: d.enclosures ?? undefined })) });
const detail = (t: TradeDetail): TradeDetail => ({
  ...trade(t), documents: arr(t.documents), tcFields: arr(t.tcFields), contractFields: arr(t.contractFields), compare: arr(t.compare),
  manualLines: arr(t.manualLines), nominations: arr(t.nominations).map((n) => ({ ...n, fields: arr(n.fields), insurance: arr(n.insurance) })),
  checks: arr(t.checks), accepted: obj(t.accepted), vesselEmails: arr(t.vesselEmails), financing: financing(t.financing),
  packs: arr(t.packs).map(pack), log: arr(t.log), noTc: !!t.noTc,
});
const mail = (m: Mail): Mail => ({ ...m, linkState: m.linkState ?? (m.trade ? 'auto' : 'none'), candidates: arr(m.candidates) });
const report = (r: Report): Report => ({ ...r, schedule: r.schedule ?? null, runs: arr(r.runs) });

/** The server may send access as `areas: {area: {view, change}}` instead of `access`; both work. */
const AREAS: Area[] = ['mailbox', 'trade', 'vessel', 'financing', 'lc', 'mis', 'admin'];
type RawMe = Me & { areas?: Partial<Record<Area, { view?: boolean; change?: boolean }>> };
const me = (r: RawMe): Me => ({
  ...r, id: r.id ?? r.name,
  access: r.access ?? Object.fromEntries(AREAS.map((k) => {
    const a = r.areas?.[k];
    return [k, a?.change ? 'edit' : a?.view ? 'view' : 'none'];
  })) as Record<Area, Access>,
});

export const liveApi: Api = {
  me: () => get<RawMe>('/me').then(me),
  mailboxSettings: () => get('/settings/mailbox'),
  masters: () => get<Masters>('/masters').then(masters),
  rules: () => get('/rules').then((r) => arr(r as never)),
  lists: () => get('/settings/lists'),
  users: () => get('/users'),
  roleMatrix: () => get('/roles'),
  templates: () => get('/templates'),
  audit: () => get('/audit'),
  reports: () => get<Report[]>('/reports').then((l) => arr(l).map(report)),
  trades: () => get<Trade[]>('/trades').then((l) => arr(l).map(trade)),
  trade: (id) => get<TradeDetail>(`/trades/${enc(id)}`).then(detail),
  mails: () => get<Mail[]>('/mails').then((l) => arr(l).map(mail)),
  lcs: () => get('/lcs'),
  mis: (f) => get(`/mis${query(f)}`),

  tradeAction: (id, action) => post<TradeDetail>(`/trades/${enc(id)}/actions`, action).then(detail),
  processMails: (ids) => post('/mails/process', { ids }),
  updateMail: (id, p) => patch<Mail>(`/mails/${enc(id)}`, p).then(mail),
  upload: (file, kind, tradeId) => {
    const fd = new FormData(); fd.append('file', file); fd.append('kind', kind); if (tradeId) fd.append('trade', tradeId);
    return post<Mail>('/uploads', fd).then(mail);
  },
  syncMailbox: () => post('/mailbox/sync'),
  saveMaster: (kind, row) => put(`/masters/${kind}/${enc('imo' in row ? row.imo : row.id)}`, row),
  uploadBankTemplate: (bank, file, kind, name, replaces) => {
    const fd = new FormData(); fd.append('file', file); fd.append('kind', kind); fd.append('name', name); if (replaces) fd.append('replaces', replaces);
    return post(`/masters/banks/${enc(bank)}/templates`, fd);
  },
  removeBankTemplate: (bank, t) => del(`/masters/banks/${enc(bank)}/templates/${enc(t)}`),
  saveRule: (rule) => put(`/rules/${enc(rule.id)}`, rule),
  saveLists: (l) => put('/settings/lists', l),
  saveTemplate: (t) => put(`/templates/${enc(t.id)}`, t),
  saveUser: (u) => put(`/users/${enc(u.id)}`, u),
  setAccess: (area, role, access) => put('/roles', { area, role, access }),
  saveThresholds: (t) => put('/settings/thresholds', t),
  downloadReport: (id, filters) => post(`/reports/${enc(id)}/excel`, filters),
  saveReportSchedule: (id, schedule) => put<Report>(`/reports/${enc(id)}/schedule`, { schedule }).then(report),
  exportView: (view, filters) => post(`/exports/${enc(view)}`, { filters }),
};
