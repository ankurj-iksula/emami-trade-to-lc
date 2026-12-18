// Purpose: small helpers shared by the admin, LC register and MIS pages: the admin page header,
// a search box, URL-backed filter state and CSV download.
// Inputs: props and the current URL. Output: React elements or a downloaded file.
// Security: CSV cells that start with = + - @ are prefixed with ' so a spreadsheet does not run them.
import { useCallback, type ReactNode } from 'react';
import { todayIso } from '@/lib/clock';
import { useSearchParams } from 'react-router';
import { useAccess } from '@/api';
import { PageHeader } from '@/components/layout/AppShell';
import { Card } from '@/components/ui/Card';
import { Empty, PageSkeleton } from '@/components/ui/display';
import { Icon } from '@/components/ui/Icon';
import { cn } from '@/lib/cn';

/** Header for an admin page, with the Admin breadcrumb. */
export function AdminHeader({ title, description, actions }: { title: string; description?: ReactNode; actions?: ReactNode }) {
  return <PageHeader title={title} description={description} actions={actions} crumbs={[{ label: 'Admin', to: '/admin' }, { label: title }]} />;
}

/** Shows an admin page only to users with view or edit rights on Admin; others see a plain sentence.
 *  The server refuses their requests anyway (403); this keeps the screen calm. */
export function AdminGate({ title, children }: { title: string; children: ReactNode }) {
  const { canView, me } = useAccess('admin');
  if (!me) return <PageSkeleton />;
  if (canView) return <>{children}</>;
  return (
    <>
      {title === 'Admin' ? <PageHeader title={title} /> : <AdminHeader title={title} />}
      <Card><Empty icon="lock" title="You do not have access to this page">Admin pages are open to Finance and to administrators. Ask an administrator if you need access.</Empty></Card>
    </>
  );
}

/** One filter value kept in the URL, so Back and a shared link keep the same view. */
export function useUrlParam(name: string, fallback = ''): [string, (v: string) => void] {
  const [params, setParams] = useSearchParams();
  const value = params.get(name) ?? fallback;
  const set = useCallback((v: string) => {
    setParams((p) => { const n = new URLSearchParams(p); if (!v || v === fallback) n.delete(name); else n.set(name, v); return n; }, { replace: true });
  }, [name, fallback, setParams]);
  return [value, set];
}

export function SearchBox({ value, onChange, label, className }: { value: string; onChange: (v: string) => void; label: string; className?: string }) {
  return (
    <div className={cn('relative w-full sm:w-72', className)}>
      <Icon name="search" className="pointer-events-none absolute left-2.5 top-1/2 size-4 -translate-y-1/2 text-ink-500" />
      <input type="search" value={value} onChange={(e) => onChange(e.target.value)} aria-label={label} placeholder={label}
        className="h-9 w-full rounded-md border border-line-strong bg-surface pl-8 pr-3 text-base placeholder:text-ink-500 hover:border-ink-400 focus:border-brand-500 focus:outline-none focus:ring-3 focus:ring-brand-100" />
    </div>
  );
}

/** Toolbar row above a list: filters on the left, a count on the right. */
export function Toolbar({ children, count }: { children: ReactNode; count?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-center gap-3 border-b border-line px-5 py-3">
      {children}
      {count != null && <div className="num ml-auto text-sm text-ink-500" aria-live="polite">{count}</div>}
    </div>
  );
}

const safe = (v: unknown) => {
  let s = v == null ? '' : String(v);
  if (/^[=+\-@]/.test(s)) s = "'" + s;
  return /[",\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
};

/** Downloads rows as a CSV file (the first row is the header). */
export function downloadCsv(fileName: string, rows: unknown[][]) {
  const blob = new Blob([rows.map((r) => r.map(safe).join(',')).join('\r\n')], { type: 'text/csv;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const a = Object.assign(document.createElement('a'), { href: url, download: fileName });
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export const today = () => todayIso();

/** Simple sort helper for table columns. */
export type SortState = { key: string; dir: 'asc' | 'desc' } | null;
export function nextSort(s: SortState, key: string): SortState {
  if (!s || s.key !== key) return { key, dir: 'asc' };
  return s.dir === 'asc' ? { key, dir: 'desc' } : null;
}
export function sortRows<T>(rows: T[], s: SortState, get: (r: T, key: string) => string | number | null) {
  if (!s) return rows;
  const m = s.dir === 'asc' ? 1 : -1;
  return [...rows].sort((a, b) => {
    const x = get(a, s.key), y = get(b, s.key);
    if (x == null || y == null) return x == null && y == null ? 0 : x == null ? 1 : -1;
    return (typeof x === 'number' && typeof y === 'number' ? x - y : String(x).localeCompare(String(y))) * m;
  });
}
