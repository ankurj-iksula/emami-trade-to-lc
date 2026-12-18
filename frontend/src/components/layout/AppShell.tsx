// Purpose: page frame (sidebar, top bar, content column) plus the shared page header and the
// sticky action bar that holds each step's decision buttons.
import { useState, type ReactNode } from 'react';
import { Link, Navigate, Outlet, ScrollRestoration, useLocation, useNavigate } from 'react-router';
import { useHasTeam, useMe } from '@/api';
import { cn } from '@/lib/cn';
import { Icon, type IconName } from '../ui/Icon';
import { Button } from '../ui/Button';
import { Card } from '../ui/Card';
import { Empty } from '../ui/display';
import { Menu } from '../ui/overlay';
import { MobileNav, Sidebar } from './Sidebar';
import { Topbar } from './Topbar';

export function AppShell() {
  const admin = useLocation().pathname.startsWith('/admin');
  const [navOpen, setNavOpen] = useState(false);
  const me = useMe().data;
  const noTeam = useHasTeam() === false;
  // An administrator without a team role works only in Admin, so every other address leads there.
  if (noTeam && me?.isAdmin && !admin) return <Navigate to="/admin" replace />;
  return (
    <div className="min-h-dvh">
      <a href="#main" className="fixed left-3 top-3 z-[70] -translate-y-24 rounded-md bg-surface px-3 py-2 font-medium shadow-(--shadow-pop) transition-transform focus:translate-y-0">Skip to content</a>
      <Sidebar admin={admin} />
      <MobileNav admin={admin} open={navOpen} onOpenChange={setNavOpen} />
      <div className="lg:pl-64">
        <Topbar admin={admin} onMenu={() => setNavOpen(true)} />
        <main id="main" className="mx-auto w-full max-w-[1400px] px-4 pb-12 pt-6 sm:px-6 lg:px-8">
          {noTeam && !me?.isAdmin ? <NoRole /> : <Outlet />}
        </main>
      </div>
      <ScrollRestoration />
    </div>
  );
}

/** A signed-in user whose account has no role yet. */
function NoRole() {
  return (<>
    <PageHeader title="Your account has no role yet" />
    <Card><Empty icon="lock" title="You can sign in, but no page is open to you yet">Ask your administrator to give your account a role in Admin, Users and access. Then reload this page.</Empty></Card>
  </>);
}

export function PageHeader({ title, description, actions, crumbs, children }: { title: ReactNode; description?: ReactNode; actions?: ReactNode; crumbs?: { label: string; to?: string }[]; children?: ReactNode }) {
  const nav = useNavigate();
  return (
    <header className="mb-6">
      {crumbs && (
        <nav aria-label="Breadcrumb" className="mb-2 flex flex-wrap items-center gap-1.5 text-sm text-ink-600">
          <button type="button" onClick={() => (window.history.length > 1 ? nav(-1) : nav(crumbs[0]?.to ?? '/'))} className="inline-flex items-center gap-1 rounded-sm font-medium text-brand-700 hover:text-brand-800">
            <Icon name="arrow-left" className="size-3.5" />Back
          </button>
          {crumbs.map((c, i) => (
            <span key={i} className="inline-flex items-center gap-1.5"><span aria-hidden="true" className="text-ink-400">/</span>
              {c.to ? <Link to={c.to} className="hover:text-ink-950 hover:underline">{c.label}</Link> : <span aria-current="page" className="text-ink-950">{c.label}</span>}
            </span>
          ))}
        </nav>
      )}
      <div className="flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-start sm:gap-x-6">
        <div className="min-w-0 sm:flex-1">
          <h1 className="text-2xl font-semibold tracking-[-0.01em] text-ink-950">{title}</h1>
          {description && <p className="mt-1 max-w-3xl text-base text-ink-600">{description}</p>}
        </div>
        {actions && <div className="flex flex-wrap items-center gap-2 max-sm:w-full">{actions}</div>}
      </div>
      {children}
    </header>
  );
}

export interface BarAction { label: string; onClick: () => void; danger?: boolean; icon?: IconName; disabled?: boolean }

/** Sticky bar at the bottom of a step: what is left on the left, the decision on the right.
 *  Order on the right: [more actions] [children, the primary last]. On phones the status is one line
 *  and the more actions move into a "More actions" menu, so the bar stays short. */
export function ActionBar({ status, children, tone, more }: { status: ReactNode; children: ReactNode; tone?: 'ok' | 'warn'; more?: BarAction[] }) {
  return (
    <div className="sticky bottom-0 z-10 -mx-4 mt-6 border-t border-line bg-surface/95 px-4 py-3 shadow-(--shadow-bar) backdrop-blur-sm sm:-mx-6 sm:px-6 lg:-mx-8 lg:px-8" role="region" aria-label="Step actions">
      <div className="mx-auto flex max-w-[1400px] flex-wrap items-center gap-x-3 gap-y-2">
        <div className={cn('flex min-w-0 flex-1 basis-full items-center gap-2 text-base text-ink-800 sm:basis-0 max-sm:text-sm', tone === 'ok' && 'text-ok')} aria-live="polite">
          {tone && <Icon name={tone === 'ok' ? 'check' : 'alert'} className={cn('size-4.5 shrink-0', tone === 'ok' ? 'text-ok' : 'text-warn')} />}
          <span className="min-w-0 max-sm:line-clamp-1" title={typeof status === 'string' ? status : undefined}>{status}</span>
        </div>
        <div className="flex items-center gap-2 max-sm:w-full max-sm:justify-end">
          {more && more.length > 0 && (<>
            <span className="contents max-sm:hidden">{more.map((a) => <Button key={a.label} variant={a.danger ? 'danger' : 'secondary'} icon={a.icon} disabled={a.disabled} onClick={a.onClick}>{a.label}</Button>)}</span>
            <span className="sm:hidden"><Menu align="end" trigger={<Button aria-label="More actions" icon="more">More</Button>} items={more.map((a) => ({ label: a.label, icon: a.icon, onClick: a.onClick, danger: a.danger, disabled: a.disabled }))} /></span>
          </>)}
          {children}
        </div>
      </div>
    </div>
  );
}
