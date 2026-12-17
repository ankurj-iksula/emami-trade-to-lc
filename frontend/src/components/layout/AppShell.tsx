// Purpose: page frame (sidebar, top bar, content column) plus the shared page header and the
// sticky action bar that holds each step's decision buttons.
import { useState, type ReactNode } from 'react';
import { Link, Outlet, ScrollRestoration, useLocation, useNavigate } from 'react-router';
import { cn } from '@/lib/cn';
import { Icon } from '../ui/Icon';
import { MobileNav, Sidebar } from './Sidebar';
import { Topbar } from './Topbar';

export function AppShell() {
  const admin = useLocation().pathname.startsWith('/admin');
  const [navOpen, setNavOpen] = useState(false);
  return (
    <div className="min-h-dvh">
      <a href="#main" className="fixed left-3 top-3 z-[70] -translate-y-24 rounded-md bg-surface px-3 py-2 font-medium shadow-(--shadow-pop) transition-transform focus:translate-y-0">Skip to content</a>
      <Sidebar admin={admin} />
      <MobileNav admin={admin} open={navOpen} onOpenChange={setNavOpen} />
      <div className="lg:pl-62">
        <Topbar admin={admin} onMenu={() => setNavOpen(true)} />
        <main id="main" className="mx-auto w-full max-w-[1400px] px-4 pb-12 pt-6 sm:px-6 lg:px-8">
          <Outlet />
        </main>
      </div>
      <ScrollRestoration />
    </div>
  );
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
      <div className="flex flex-wrap items-start gap-x-6 gap-y-3">
        <div className="min-w-0 flex-1">
          <h1 className="text-2xl font-semibold tracking-[-0.01em] text-ink-950">{title}</h1>
          {description && <p className="mt-1 max-w-3xl text-base text-ink-600">{description}</p>}
        </div>
        {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
      </div>
      {children}
    </header>
  );
}

/** Sticky bar at the bottom of a step: what is left on the left, the decision on the right. */
export function ActionBar({ status, children, tone }: { status: ReactNode; children: ReactNode; tone?: 'ok' | 'warn' }) {
  return (
    <div className="sticky bottom-0 z-10 -mx-4 mt-8 border-t border-line bg-surface/95 px-4 py-3 shadow-(--shadow-bar) backdrop-blur-sm sm:-mx-6 sm:px-6 lg:-mx-8 lg:px-8" role="region" aria-label="Step actions">
      <div className="mx-auto flex max-w-[1400px] flex-wrap items-center gap-3">
        <div className={cn('flex min-w-0 flex-1 basis-full items-center gap-2 text-base text-ink-800 sm:basis-0 max-sm:text-sm', tone === 'ok' && 'text-ok')} aria-live="polite">
          {tone && <Icon name={tone === 'ok' ? 'check' : 'alert'} className={cn('size-4.5', tone === 'ok' ? 'text-ok' : 'text-warn')} />}
          <span className="min-w-0">{status}</span>
        </div>
        <div className="flex flex-wrap items-center gap-2 max-sm:w-full max-sm:justify-end">{children}</div>
      </div>
    </div>
  );
}
