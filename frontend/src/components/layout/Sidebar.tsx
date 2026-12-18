// Purpose: left navigation. Workspace shows work queues with live counts; Admin shows masters,
// rules and access. On screens below 1024px the same list opens as a drawer from the menu button.
import { NavLink, useLocation } from 'react-router';
import { Drawer } from '@base-ui/react/drawer';
import { useHasTeam, useMailbox, useMails, useMe, usePlan, useTrades } from '@/api';
import type { StepNo } from '@/api/types';
import { STEP_NAMES } from '@/api/domain';
import { cn } from '@/lib/cn';
import { Icon, type IconName } from '../ui/Icon';
import { BrandMark } from './BrandMark';

interface Item { to: string; label: string; icon?: IconName; step?: StepNo; count?: number; end?: boolean }

function useWorkspaceNav(): { title: string; items: Item[] }[] {
  const trades = useTrades().data ?? [];
  const mails = useMails().data ?? [];
  const access = useMe().data?.access;
  const plan = usePlan();
  const team = useHasTeam() !== false;
  const open = (s: StepNo) => trades.filter((t) => t.current === s && t.status[s] === 'active').length;
  if (!team) return [];
  return [
    { title: 'Work', items: [
      { to: '/', label: 'My work', icon: 'home', end: true },
      { to: '/mailbox', label: 'Mailbox', icon: 'mail', count: mails.filter((m) => m.box === 'in' && m.state === 'new').length },
      { to: '/trades', label: 'All trades', icon: 'trades', end: true },
      ...(plan.allowed ? [{ to: '/plan', label: 'LC plan', icon: 'calendar' as const, count: plan.data?.openQuestions }] : []),
    ] },
    { title: 'Queues by step', items: ([1, 2, 3, 4, 5] as StepNo[]).map((s) => ({ to: `/trades?step=${s}`, label: STEP_NAMES[s], step: s, count: open(s) })) },
    { title: 'Track and report', items: [
      ...(access?.lc !== 'none' ? [{ to: '/lcs', label: 'LC register', icon: 'register' as const }] : []),
      ...(access?.mis !== 'none' ? [{ to: '/reports', label: 'MIS and reports', icon: 'chart' as const }] : []),
    ] },
  ].filter((g) => g.items.length) as { title: string; items: Item[] }[];
}

const ADMIN: { title: string; items: Item[] }[] = [
  { title: 'System', items: [{ to: '/admin', label: 'Overview', icon: 'activity', end: true }, { to: '/admin/mailbox', label: 'Mailbox and reading', icon: 'mail' }, { to: '/admin/audit', label: 'Audit log', icon: 'history' }] },
  { title: 'Masters', items: [{ to: '/admin/suppliers', label: 'Suppliers', icon: 'users' }, { to: '/admin/banks', label: 'Banks and templates', icon: 'bank' }, { to: '/admin/vessels', label: 'Vessels', icon: 'ship' }, { to: '/admin/commodities', label: 'Commodities', icon: 'box' }, { to: '/admin/ports', label: 'Ports', icon: 'anchor' }] },
  { title: 'Rules and templates', items: [{ to: '/admin/rules', label: 'Vessel checks', icon: 'shield' }, { to: '/admin/templates', label: 'Email templates and lists', icon: 'template' }] },
  { title: 'Access', items: [{ to: '/admin/users', label: 'Users and access', icon: 'lock' }] },
];

function NavItem({ it, onNavigate }: { it: Item; onNavigate?: () => void }) {
  const loc = useLocation();
  const stepActive = it.step != null && loc.pathname === '/trades' && new URLSearchParams(loc.search).get('step') === String(it.step);
  return (
    <NavLink to={it.to} end={it.end} onClick={onNavigate}
      className={({ isActive }) => {
        const on = it.step != null ? stepActive : isActive && !(it.to === '/trades' && loc.search.includes('step='));
        return cn('group flex min-h-9 items-center gap-2.5 rounded-md px-3 py-1.5 text-base leading-snug text-nav-text transition-colors hover:bg-nav-hover hover:text-white', on && 'bg-nav-active font-medium text-white shadow-[inset_2px_0_0_var(--color-nav-accent)]');
      }}>
      {it.step != null
        ? <span className="grid size-5 place-items-center rounded-full border border-nav-muted text-xs font-semibold text-nav-text group-hover:border-white">{it.step}</span>
        : <Icon name={it.icon!} className="size-4.5 text-nav-muted group-hover:text-white" />}
      <span className="min-w-0 flex-1">{it.label}</span>
      {!!it.count && <span className="num min-w-6 rounded-full bg-white/12 px-1.5 text-center text-xs font-semibold text-white" aria-label={`${it.count} open`}>{it.count}</span>}
    </NavLink>
  );
}

function NavBody({ admin, onNavigate }: { admin: boolean; onNavigate?: () => void }) {
  const ws = useWorkspaceNav();
  const box = useMailbox().data;
  const me = useMe().data;
  const noRole = useHasTeam() === false && !me?.isAdmin;
  const groups = noRole ? [] : admin ? ADMIN : ws;
  return (
    <div className="flex h-full flex-col bg-nav">
      <div className="flex h-16 items-center px-4"><BrandMark /></div>
      {admin && <div className="mx-4 mb-1 rounded-md bg-white/8 px-3 py-1.5 text-xs font-semibold text-nav-accent">Administration</div>}
      <nav aria-label={admin ? 'Administration' : 'Workspace'} className="flex-1 overflow-y-auto px-3 pb-4">
        {groups.map((g) => (
          <div key={g.title} className="mt-5 first:mt-3">
            <div className="px-3 pb-1.5 text-xs font-medium text-nav-muted">{g.title}</div>
            <div className="space-y-0.5">{g.items.map((it) => <NavItem key={it.to} it={it} onNavigate={onNavigate} />)}</div>
          </div>
        ))}
      </nav>
      <div className="border-t border-white/10 px-5 py-3 text-xs leading-5 text-nav-muted">
        {admin ? 'Every change here is written to the audit log.' : box && (!box.address ? <div className="flex items-center gap-1.5"><span className="size-1.5 rounded-full bg-nav-muted" />No mailbox connected</div> : <>
          <div className="flex items-center gap-1.5"><span className={cn('size-1.5 rounded-full', box.connected ? 'bg-nav-ok' : 'bg-bad')} />Trade mailbox {box.connected ? 'connected' : 'disconnected'}</div>
          <div title={box.address}>{box.lastSync ? `Last checked ${box.lastSync.length > 5 ? box.lastSync : `at ${box.lastSync}`}` : 'Not checked yet'}</div>
        </>)}
      </div>
    </div>
  );
}

export function Sidebar({ admin }: { admin: boolean }) {
  return <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 lg:block"><NavBody admin={admin} /></aside>;
}

export function MobileNav({ admin, open, onOpenChange }: { admin: boolean; open: boolean; onOpenChange: (o: boolean) => void }) {
  return (
    <Drawer.Root open={open} onOpenChange={onOpenChange} swipeDirection="left">
      <Drawer.Portal>
        <Drawer.Backdrop className="fixed inset-0 z-40 bg-ink-950/40 transition-opacity duration-200 data-ending-style:opacity-0 data-starting-style:opacity-0 lg:hidden" />
        <Drawer.Viewport className="fixed inset-0 z-50 flex lg:hidden">
          <Drawer.Popup className="h-full w-72 max-w-[85vw] outline-none transition-transform duration-300 ease-(--ease-out-expo) [transform:translateX(var(--drawer-swipe-movement-x))] data-ending-style:-translate-x-full data-starting-style:-translate-x-full">
            <Drawer.Title className="sr-only">Navigation</Drawer.Title>
            <NavBody admin={admin} onNavigate={() => onOpenChange(false)} />
          </Drawer.Popup>
        </Drawer.Viewport>
      </Drawer.Portal>
    </Drawer.Root>
  );
}
