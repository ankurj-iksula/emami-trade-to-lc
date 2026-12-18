// Purpose: the live implementation of Api against the Django REST backend under /api.
// Security: the session cookie from Entra ID sign-in is sent with every call; unsafe methods
// send Django's CSRF token from the csrftoken cookie. No token is stored in the browser.
// Errors: 401 sends the user to /api/auth/login and back; 403 and other non-2xx answers raise
// ApiError with the server's message. Lists the screens loop over are never null.
import { ApiError, type Api, type PlanAction, type TradeAction } from './contract';
import { when } from '@/lib/format';
import type { Access, Area, AuditEntry, Company, FieldDoc, FundingQuote, Lc, Lists, Mail, MailboxSettings, Masters, Me, MisData, Pack, Plan, PlanColumns, PlanLine, PlanLineDetail, QuotePart, Report, Supplier, SwiftField, TcField, Template, Trade, TradeDetail, Vessel, VesselReview } from './types';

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
  if (!res.ok) {
    const data = await res.json().catch(() => ({})) as { code?: unknown };
    throw new ApiError(errorText(data) || 'You do not have access to do this.', res.status, typeof data?.code === 'string' ? data.code : '');
  }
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
const supplier = (s: Supplier): Supplier => ({ ...s, short: s.short || s.name, banks: arr(s.banks), clauses: arr(s.clauses), documents: arr(s.documents), conditions: arr(s.conditions) });
const masters = (m: Masters): Masters => ({
  suppliers: arr(m.suppliers).map(supplier), banks: arr(m.banks).map((b) => ({ ...b, short: b.short || b.name, templates: arr(b.templates), bankText: { presentation: b.bankText?.presentation ?? '', charges: b.bankText?.charges ?? '', instructions: b.bankText?.instructions ?? '' } })),
  commodities: arr(m.commodities), ports: arr(m.ports).map((p) => ({ ...p, code: p.code ?? '' })), vessels: arr(m.vessels).map(vessel),
});
/** The server numbers trades 1, 2, 3. People see and search T-1, T-2, T-3, so the number is
 *  labelled on the way in and unlabelled on the way out. */
const tid = (id: string): string => (/^\d+$/.test(id) ? `T-${id}` : id);
const raw = (id: string): string => id.replace(/^T-(?=\d+$)/, '');
const rawTrade = <T extends object>(f: T): T => ('trade' in f && typeof f.trade === 'string' ? { ...f, trade: raw(f.trade) } : f);
/** "2027-01-05 to 2027-01-31" reads as "05 Jan 2027 to 31 Jan 2027". */
const dates = (x: string | null | undefined) => (x ?? '').replace(/\d{4}-\d{2}-\d{2}/g, (d) => when(d));
/** What an audit line is about, in words: the server sends record names such as "trades.Trade 1". */
const RECORD: Record<string, string> = { 'extraction.Extraction': 'Email reading', 'vessels.VesselNomination': 'Vessel nomination', 'mailbox.Email': 'Email', 'plan.LCLine': 'LC line', 'plan.PlanVersion': 'LC plan version', 'financing.FundingQuote': 'Funding quote', 'financing.FinancingRequest': 'Financing request', 'lc.LcApplication': 'LC application' };
const refText = (ref: string): string => {
  const m = /^([a-z]+\.[A-Za-z]+) (\S+)$/.exec(ref);
  if (!m) return tid(ref);
  if (m[1] === 'trades.Trade') return tid(m[2]);
  return `${RECORD[m[1]] ?? m[1].split('.')[1].replace(/([a-z])([A-Z])/g, (_, a, b) => `${a} ${b.toLowerCase()}`)} ${m[2]}`;
};
/** The server's field keys for the TC and the vessel nomination, and the keys the screens use. */
const KEYS: Partial<Record<FieldDoc, Record<string, string>>> = {
  tc: { contract_no: 'tcNumber', trade_date: 'tradeDate', seller_address: 'sellerAddress', payment_terms: 'payment', shipment_window: 'shipmentWindow', quality_spec: 'quality' },
  q88: { vessel_name: 'vesselName', imo_number: 'imo', contract_no: 'contractRef', built_year: 'built', cargo_capacity_m3: 'capacityCbm', classification_society: 'classSociety', insurance_status: 'piClub', hm_insurance: 'hmInsurer', last_drydock: 'lastDrydock', sire_last: 'lastSire', discharge_port: 'dischargePort' },
};
const keysIn = (doc: FieldDoc, l: TcField[] | null | undefined) => arr(l).map((f) => ({ ...f, key: KEYS[doc]?.[f.key] ?? f.key }));
const keyOut = (a: TradeAction): TradeAction => {
  if (!['editField', 'revertField', 'checkField', 'pickValue'].includes(a.type)) return a;
  const f = a as Extract<TradeAction, { type: 'checkField' }>;
  const k = Object.entries(KEYS[f.doc ?? 'tc'] ?? {}).find(([, v]) => v === f.key)?.[0];
  return k ? { ...f, key: k } : a;
};
const audit = (a: AuditEntry): AuditEntry => ({ ...a, what: dates(a.what), ref: refText(a.ref ?? '') });
// The server marks every step after the open one "waiting"; the screens call that "Not yet open" and
// keep "waiting" for a step that waits on the counterparty.
const steps = (t: Trade) => Object.fromEntries(Object.entries(obj(t.status)).filter(([k, v]) => !(v === 'waiting' && Number(k) > t.current))) as Trade['status'];
const trade = <T extends Trade>(t: T): T => ({
  ...t, id: tid(t.id), status: steps(t), doneNotes: obj(t.doneNotes), shipment: dates(t.shipment),
});
const part = (p: QuotePart | null | undefined): QuotePart | null => (p ? { bank: p.bank ?? '', rate: p.rate ?? null, confidence: p.confidence ?? null, checked: !!p.checked, terms: p.terms ?? null } : null);
/** The cost statement comes as a file id. */
const statement = (c: FundingQuote['costStatement'] | string | undefined) => (!c ? null : typeof c === 'string' ? { fileId: c, name: 'Cost statement' } : c);
const quote = (q: FundingQuote): FundingQuote => ({ ...q, conf: part(q.conf), interim: part(q.interim), ra: part(q.ra), toCheck: arr(q.toCheck), doubts: arr(q.doubts).map(dates), goAhead: q.goAhead ?? null, costStatement: statement(q.costStatement) });
const line = <T extends PlanLine>(l: T): T => ({
  ...l, trade: l.trade ? tid(l.trade) : null, tradeName: l.tradeName ?? null, vesselChoices: arr(l.vesselChoices), waitingFor: arr(l.waitingFor),
  payment: l.payment ?? { kind: '', days: null, text: '' }, quote: l.quote ? quote(l.quote) : null,
});
/** Without titles the names in the rows are used. */
const columns = (c: PlanColumns): PlanColumns => ({ ...c, fields: arr(c.fields), missing: arr(c.missing), saved: c.saved ?? null, suggested: c.suggested ?? null, sheets: arr(c.sheets).map((s) => ({ ...s, rows: arr(s.rows), titles: s.titles ?? arr(s.rows) })) });
const plan = <T extends Plan>(p: T): T => ({
  ...p, versions: arr(p.versions), lines: arr(p.lines).map(line), openQuestions: p.openQuestions ?? 0, columns: p.columns ? columns(p.columns) : null,
  changes: arr(p.changes).map((c) => ({ ...c, from: c.from ? dates(c.from) : null, to: c.to ? dates(c.to) : null, why: c.why ? dates(c.why) : null })),
});
const planOut = (a: PlanAction): PlanAction =>
  a.type === 'linkLines' ? { ...a, trade: raw(a.trade) } : a.type === 'changeLine' && a.changes.trade ? { ...a, changes: { ...a.changes, trade: raw(a.changes.trade) } } : a;
/** The review of one vessel in play: its dates read as 31 Jan 2027. */
const review = (v: VesselReview): VesselReview => ({
  ...v, checks: arr(v.checks).map((c) => ({ ...c, crit: dates(c.crit), actual: dates(c.actual), note: dates(c.note) })),
  accepted: obj(v.accepted), vesselEmails: arr(v.vesselEmails).map((e) => ({ ...e, what: dates(e.what) })),
});
/** LC draft fields: the server calls the expiry date "expiry"; its dates read as 31 Jan 2027. */
const swift = (f: SwiftField): SwiftField => ({ ...f, key: f.key === 'expiry' ? 'expiryDate' : f.key, value: /^\d{4}-\d{2}-\d{2}$/.test(f.value ?? '') ? when(f.value) : f.value ?? '' });
const pack = (p: Pack): Pack => ({ ...p, swift: arr(p.swift).map(swift), blocks: arr(p.blocks), problems: arr(p.problems), needsCheck: !!p.needsCheck, edits: obj(p.edits), declarations: { ...p.declarations, femaValues: obj(p.declarations?.femaValues) }, docs: arr(p.docs).map((d) => ({ ...d, enclosures: d.enclosures ?? undefined })) });
const detail = (t: TradeDetail): TradeDetail => ({
  ...trade(t),
  // A contract uploaded with no TC: there was no step 1 to confirm.
  ...(t.noTc ? { status: { ...steps(t), 1: 'skipped' as const }, doneNotes: { ...obj(t.doneNotes), 1: 'No trade confirmation. The contract was uploaded by hand.' } } : {}),
  documents: arr(t.documents), tcFields: keysIn('tc', t.tcFields), contractFields: arr(t.contractFields), compare: arr(t.compare),
  manualLines: arr(t.manualLines), nominations: arr(t.nominations).map((n) => ({ ...n, fields: keysIn('q88', n.fields), insurance: arr(n.insurance) })),
  vessels: arr(t.vessels).map(review), lines: arr(t.lines).map(line), suggestedLines: arr(t.suggestedLines).map(line),
  lineTotals: t.lineTotals ?? { total: 0, low: null, high: null, ok: false, text: null }, financing: { ready: !!t.financing?.ready, reasons: arr(t.financing?.reasons) },
  quoteRequest: t.quoteRequest ? { ...t.quoteRequest, lines: arr(t.quoteRequest.lines) } : null, bankAsks: { on: !!t.bankAsks?.on, texts: obj(t.bankAsks?.texts), banks: arr(t.bankAsks?.banks), asks: arr(t.bankAsks?.asks).map((a) => ({ ...a, parts: arr(a.parts) })) },
  packs: arr(t.packs).map(pack), log: arr(t.log).map(audit), noTc: !!t.noTc,
});
/** Two merge fields have other names on the server: contract_ref and quantity_mt. */
const MERGE: [string, string][] = [['contract_ref', 'contract'], ['quantity_mt', 'qty']];
const merge = (x: Template, from: 0 | 1): Template => {
  // The request to finance uses {contract} on the server too.
  if (x.id === 'quote_request') return { ...x, subject: x.subject ?? '', body: x.body ?? '' };
  const f = (z: string) => MERGE.reduce((a, m) => a.replaceAll(`{${m[from]}}`, `{${m[1 - from]}}`), z ?? '');
  return { ...x, subject: f(x.subject), body: f(x.body) };
};
const sizeText = (s: string | null | undefined) => (s === '0 KB' ? 'Under 1 KB' : s ?? null);
const mail = (m: Mail): Mail => ({ ...m, size: sizeText(m.size), files: arr(m.files).map((f) => ({ ...f, size: sizeText(f.size) })), trade: m.trade ? tid(m.trade) : m.trade, linkState: m.linkState ?? (m.trade ? 'auto' : 'none'), candidates: arr(m.candidates).map(tid) });
const report = (r: Report): Report => ({ ...r, schedule: r.schedule ?? null, runs: arr(r.runs), failure: r.failure ?? null, canRun: r.canRun !== false });

/** The server may send access as `areas: {area: {view, change}}` instead of `access`; both work. */
const AREAS: Area[] = ['mailbox', 'trade', 'vessel', 'financing', 'lc', 'mis', 'admin', 'lc_plan', 'go_ahead'];
/** `access` has no entry for the LC plan and the go-ahead; those two come from `areas`. */
type RawMe = Omit<Me, 'access'> & { access?: Partial<Record<Area, Access>>; areas?: Partial<Record<Area, { view?: boolean; change?: boolean }>> };
const me = (r: RawMe): Me => ({
  ...r, id: r.id ?? r.name,
  access: Object.fromEntries(AREAS.map((k) => {
    const given = r.access?.[k], a = r.areas?.[k];
    return [k, given ?? (a?.change ? 'edit' : a?.view ? 'view' : 'none')];
  })) as Record<Area, Access>,
});

const company = (c: Company): Company => ({ ...c, financeEmail: c.financeEmail ?? '', askBanks: c.askBanks !== false, packCheck: c.packCheck !== false });

export const liveApi: Api = {
  me: () => get<RawMe>('/me').then(me),
  mailboxSettings: () => get<MailboxSettings>('/settings/mailbox').then((b) => ({ ...b, lastSync: b.lastSync ? when(b.lastSync) : '' })),
  masters: () => get<Masters>('/masters').then(masters),
  rules: () => get('/rules').then((r) => arr(r as never)),
  lists: () => get<Lists>('/settings/lists').then((l) => ({ classSocieties: arr(l.classSocieties), oglStatuses: arr(l.oglStatuses), referenceRates: arr(l.referenceRates) })),
  company: () => get<Company>('/settings/company').then(company),
  users: () => get('/users'),
  roleMatrix: () => get('/roles'),
  templates: () => get<Template[]>('/templates').then((l) => arr(l).map((x) => merge(x, 0))),
  audit: () => get<AuditEntry[]>('/audit').then((l) => arr(l).map(audit)),
  reports: () => get<Report[]>('/reports').then((l) => arr(l).map(report)),
  trades: () => get<Trade[]>('/trades').then((l) => arr(l).map(trade)),
  trade: (id) => get<TradeDetail>(`/trades/${enc(raw(id))}`).then(detail),
  mails: () => get<Mail[]>('/mails').then((l) => arr(l).map(mail)),
  lcs: () => get<Lc[]>('/lcs').then((l) => arr(l).map((x) => ({ ...x, trade: tid(x.trade), tc: x.tc ?? '', line: x.line ?? null, name: x.name ?? null, givenOn: x.givenOn ?? null, confPct: x.confPct ?? null }))),
  mis: (f) => get<MisData>(`/mis${query(rawTrade(f))}`).then((d) => ({
    ...d, rows: arr(d.rows).map((x) => ({ ...x, tradeId: tid(x.tradeId), confPct: x.confPct ?? null })),
    choices: { suppliers: arr(d.choices?.suppliers), vessels: arr(d.choices?.vessels) },
  })),

  plan: () => get<Plan>('/plan').then(plan),
  planLine: (id) => get<PlanLineDetail>(`/plan/lines/${enc(id)}`).then((l) => ({ ...line(l), history: arr(l.history).map((h) => ({ ...h, what: dates(h.what) })) })),
  planColumns: (v) => get<PlanColumns>(`/plan/versions/${enc(v)}/columns`).then(columns),
  planAction: (a) => post<Plan & { message?: string }>('/plan/actions', planOut(a)).then(plan),

  tradeAction: (id, action) => post<TradeDetail>(`/trades/${enc(raw(id))}/actions`, keyOut(action)).then(detail),
  processMails: (ids) => post('/mails/process', { ids }),
  updateMail: (id, p) => patch<Mail>(`/mails/${enc(id)}`, rawTrade(p)).then(mail),
  upload: (file, kind, tradeId) => {
    const fd = new FormData(); fd.append('file', file); fd.append('kind', kind); if (tradeId) fd.append('trade', raw(tradeId));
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
  saveCompany: (c) => put<Company>('/settings/company', c).then(company),
  saveTemplate: (t) => put<Template>(`/templates/${enc(t.id)}`, merge(t, 1)).then((x) => merge(x, 0)),
  saveUser: (u) => put(`/users/${enc(u.id)}`, u),
  saveThresholds: (t) => put('/settings/thresholds', t),
  downloadReport: (id, filters) => post(`/reports/${enc(id)}/excel`, rawTrade(filters)),
  saveReportSchedule: (id, schedule) => put<Report>(`/reports/${enc(id)}/schedule`, { schedule }).then(report),
  exportView: (view, filters) => post(`/exports/${enc(view)}`, { filters: rawTrade(filters) }),
  // The server ends the session; with Entra ID it signs out there too. Then show the sign-in page.
  signOut: () => post<void>('/auth/logout').catch(() => undefined).then(() => { window.location.assign('/api/auth/login'); }),
};
