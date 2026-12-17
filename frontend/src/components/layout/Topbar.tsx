// Purpose: top bar with menu button (small screens), search, workspace/admin switch,
// notifications (trades waiting for the user) and the signed-in user.
import { Link, useNavigate } from 'react-router';
import { useQueryClient } from '@tanstack/react-query';
import { Popover } from '@base-ui/react/popover';
import { useMe, useTrades, API_MODE } from '@/api';
import { demoSignInAs, demoUsers } from '@/api/mock/adapter';
import { cn } from '@/lib/cn';
import { Icon } from '../ui/Icon';
import { Avatar } from '../ui/display';
import { Menu } from '../ui/overlay';
import { GlobalSearch } from './GlobalSearch';

function Notifications() {
  const trades = (useTrades().data ?? []).filter((t) => t.needsMe);
  const nav = useNavigate();
  return (
    <Popover.Root>
      <Popover.Trigger aria-label={`Notifications, ${trades.length} trades need your action`}
        className="relative grid size-9 place-items-center rounded-md text-ink-600 hover:bg-surface-3 hover:text-ink-950 data-popup-open:bg-surface-3">
        <Icon name="bell" className="size-4.5" />
        {trades.length > 0 && <span className="num absolute right-1 top-1 grid min-w-4 place-items-center rounded-full bg-bad px-1 text-[0.6875rem] font-semibold leading-4 text-white">{trades.length}</span>}
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Positioner sideOffset={8} align="end" className="z-50">
          <Popover.Popup className="w-[min(24rem,calc(100vw-1rem))] origin-(--transform-origin) rounded-lg border border-line bg-surface shadow-(--shadow-pop) transition-[opacity,scale] duration-150 data-ending-style:scale-95 data-ending-style:opacity-0 data-starting-style:scale-95 data-starting-style:opacity-0">
            <div className="flex items-center border-b border-line px-4 py-3"><Popover.Title className="text-base font-semibold">Needs your action</Popover.Title><span className="ml-auto text-sm text-ink-500">{trades.length} open</span></div>
            <ul className="max-h-96 overflow-y-auto py-1">
              {trades.map((t) => (
                <li key={t.id}>
                  <Popover.Close render={<button type="button" />} onClick={() => nav(`/trades/${t.id}/${t.current}`)}
                    className="flex w-full items-start gap-3 px-4 py-2.5 text-left hover:bg-surface-2">
                    <span className="num mt-0.5 grid size-5 shrink-0 place-items-center rounded-full bg-brand-50 text-xs font-semibold text-brand-700">{t.current}</span>
                    <span className="min-w-0 text-base"><span className="font-medium">{t.id}</span> <span className="text-ink-600">{t.next}</span></span>
                  </Popover.Close>
                </li>
              ))}
            </ul>
          </Popover.Popup>
        </Popover.Positioner>
      </Popover.Portal>
    </Popover.Root>
  );
}

function AreaSwitch({ admin }: { admin: boolean }) {
  const base = 'inline-flex h-7 items-center rounded-md px-3 text-sm font-medium transition-colors';
  return (
    <nav aria-label="Area" className="inline-flex rounded-lg bg-surface-3 p-1 max-sm:hidden">
      <Link to="/" aria-current={!admin ? 'page' : undefined} className={cn(base, !admin ? 'bg-surface text-ink-950 shadow-(--shadow-card)' : 'text-ink-600 hover:text-ink-950')}>Workspace</Link>
      <Link to="/admin" aria-current={admin ? 'page' : undefined} className={cn(base, admin ? 'bg-surface text-ink-950 shadow-(--shadow-card)' : 'text-ink-600 hover:text-ink-950')}>Admin</Link>
    </nav>
  );
}

/** Demo only: sign in as another demo user, to show what each role sees and the two-person approvals. */
function DemoSignIn() {
  const qc = useQueryClient();
  const me = useMe().data;
  return (
    <Menu align="end"
      trigger={<button type="button" className="flex h-8 items-center gap-1.5 rounded-md border border-line px-2 text-sm font-medium text-ink-700 hover:bg-surface-3 max-md:hidden"><Icon name="users" className="size-4 text-ink-500" />Sign in as</button>}
      items={demoUsers().map((u) => ({
        label: `${u.name} (${u.role})${u.id === me?.id ? ', signed in' : ''}`,
        onClick: () => { demoSignInAs(u.id); void qc.invalidateQueries(); },
      }))} />
  );
}

export function Topbar({ admin, onMenu }: { admin: boolean; onMenu: () => void }) {
  const me = useMe().data;
  const nav = useNavigate();
  return (
    <header className="sticky top-0 z-20 flex h-16 items-center gap-3 border-b border-line bg-surface/95 px-4 backdrop-blur-sm sm:px-6">
      <button type="button" onClick={onMenu} aria-label="Open navigation" className="grid size-9 place-items-center rounded-md text-ink-600 hover:bg-surface-3 lg:hidden"><Icon name="menu" className="size-5" /></button>
      <GlobalSearch />
      <div className="ml-auto flex items-center gap-2">
        {API_MODE === 'mock' && <span className="rounded-md border border-warn-line bg-warn-soft px-2 py-0.5 text-xs font-medium text-warn max-md:hidden" title="Screens use demo data. Set VITE_API_MODE=live to use the backend.">Demo data</span>}
        {API_MODE === 'mock' && <DemoSignIn />}
        {me?.isAdmin && <AreaSwitch admin={admin} />}
        <Notifications />
        {me && (
          <Menu align="end" trigger={<button type="button" className="flex items-center gap-2 rounded-md py-1 pl-1 pr-2 hover:bg-surface-3" aria-label={`Account: ${me.name}`}><Avatar initials={me.initials} /><span className="text-left max-xl:hidden"><span className="block text-sm font-medium leading-4">{me.name}</span><span className="block text-xs text-ink-500">{me.role}</span></span></button>}
            items={[
              ...(me.isAdmin ? [{ label: admin ? 'Go to workspace' : 'Go to admin', icon: 'settings' as const, onClick: () => nav(admin ? '/' : '/admin') }] : []),
              { label: 'Sign out', icon: 'logout' as const, onClick: () => window.location.assign('/api/auth/logout') },
            ]} />
        )}
      </div>
    </header>
  );
}
