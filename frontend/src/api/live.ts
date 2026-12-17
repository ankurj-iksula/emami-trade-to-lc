// Purpose: the live implementation of Api against the Django REST backend under /api.
// Security: the session cookie from Entra ID sign-in is sent with every call; unsafe methods
// send Django's CSRF token from the csrftoken cookie. No token is stored in the browser.
// Errors: a non-2xx answer raises ApiError with the server's "detail" message.
import { ApiError, type Api } from './contract';

function csrf() {
  return document.cookie.split('; ').find((c) => c.startsWith('csrftoken='))?.split('=')[1] ?? '';
}

async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  const res = await fetch('/api' + path, {
    method, credentials: 'same-origin',
    headers: { Accept: 'application/json', ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}), ...(method !== 'GET' ? { 'X-CSRFToken': csrf() } : {}) },
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  if (res.status === 401) { window.location.assign('/api/auth/login?next=' + encodeURIComponent(location.pathname)); throw new ApiError('Signing in again.', 401); }
  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    throw new ApiError(typeof data.detail === 'string' ? data.detail : 'The server could not complete this request. Please try again.', res.status);
  }
  return res.status === 204 ? (undefined as T) : res.json();
}

const get = <T,>(p: string) => call<T>('GET', p);
const post = <T,>(p: string, b?: unknown) => call<T>('POST', p, b ?? {});
const put = <T,>(p: string, b: unknown) => call<T>('PUT', p, b);

export const liveApi: Api = {
  me: () => get('/me'),
  mailboxSettings: () => get('/settings/mailbox'),
  masters: () => get('/masters'),
  rules: () => get('/rules'),
  users: () => get('/users'),
  roleMatrix: () => get('/roles'),
  templates: () => get('/templates'),
  audit: () => get('/audit'),
  reports: () => get('/reports'),
  trades: () => get('/trades'),
  trade: (id) => get(`/trades/${encodeURIComponent(id)}`),
  mails: () => get('/mails'),
  lcs: () => get('/lcs'),
  tradeAction: (id, action) => post(`/trades/${encodeURIComponent(id)}/actions`, action),
  processMails: (ids) => post('/mails/process', { ids }),
  syncMailbox: () => post('/mailbox/sync'),
  saveMaster: (kind, row) => put(`/masters/${kind}/${encodeURIComponent('imo' in row ? row.imo : row.id)}`, row),
  saveRule: (rule) => put(`/rules/${rule.id}`, rule),
  saveTemplate: (t) => put(`/templates/${t.id}`, t),
  saveUser: (u) => put(`/users/${encodeURIComponent(u.id)}`, u),
  setAccess: (area, role, access) => put('/roles', { area, role, access }),
  saveThresholds: (t) => put('/settings/thresholds', t),
  downloadReport: (id, filters) => post(`/reports/${id}/excel`, filters),
};
