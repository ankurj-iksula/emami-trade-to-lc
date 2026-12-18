// Purpose: every route of the app. Heavy screens (charts, grids, admin) load on demand.
import { lazy, Suspense, type ComponentType, type ReactNode } from 'react';
import { createBrowserRouter, useNavigate } from 'react-router';
import { useAccess } from '@/api';
import type { Area } from '@/api/types';
import { AppShell, PageHeader } from '@/components/layout/AppShell';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Empty, PageSkeleton } from '@/components/ui/display';
import { HomePage } from '@/features/home/HomePage';
import { MailboxPage } from '@/features/mailbox/MailboxPage';
import { TradesPage } from '@/features/trades/TradesPage';
import { TradeWorkspace } from '@/features/trades/TradeWorkspace';

const lazyPage = (load: () => Promise<{ default: ComponentType }>) => {
  const C = lazy(load);
  return <Suspense fallback={<PageSkeleton />}><C /></Suspense>;
};

function NotFound() {
  const nav = useNavigate();
  return (<>
    <PageHeader title="Page not found" description="Check the address, or go back to your work list." />
    <Card><Empty icon="search" title="This page does not exist" action={<Button variant="primary" onClick={() => nav('/')}>Go to My work</Button>}>The link may be old, or the item was removed.</Empty></Card>
  </>);
}

/** Shown inside the normal frame when one page fails, so the menu and the search still work. */
function PageError() {
  const nav = useNavigate();
  return (<>
    <PageHeader title="This page could not be shown" description="Your work is saved. Reload the page, or go back to your work list." />
    <Card><Empty icon="alert" title="Something went wrong on this page" action={<div className="flex flex-wrap justify-center gap-2"><Button onClick={() => nav('/')}>Go to My work</Button><Button variant="primary" icon="refresh" onClick={() => window.location.reload()}>Reload the page</Button></div>}>If it happens again, tell your administrator which page it was.</Empty></Card>
  </>);
}

/** A page only some roles may open; the others read who can, in the normal page frame. */
function Guard({ area, title, children }: { area: Area; title: string; children: ReactNode }) {
  const { canView, me } = useAccess(area);
  if (!me) return <PageSkeleton />;
  if (canView) return children;
  return (<>
    <PageHeader title={title} />
    <Card><Empty icon="lock" title="Your role does not include this page">Ask your administrator if you need it for your work.</Empty></Card>
  </>);
}

export const router = createBrowserRouter([
  {
    element: <AppShell />,
    children: [{ errorElement: <PageError />, children: [
      { path: '/', element: <HomePage /> },
      { path: '/mailbox', element: <MailboxPage /> },
      { path: '/trades', element: <TradesPage /> },
      { path: '/trades/:id/:step?', element: <TradeWorkspace /> },
      { path: '/plan', element: <Guard area="lc_plan" title="LC plan">{lazyPage(() => import('@/features/plan/PlanPage'))}</Guard> },
      { path: '/lcs', element: <Guard area="lc" title="LC register">{lazyPage(() => import('@/features/lcs/LcRegisterPage'))}</Guard> },
      { path: '/reports', element: <Guard area="mis" title="MIS and reports">{lazyPage(() => import('@/features/mis/MisPage'))}</Guard> },
      { path: '/admin', element: lazyPage(() => import('@/features/admin/AdminOverview')) },
      { path: '/admin/mailbox', element: lazyPage(() => import('@/features/admin/MailboxSettingsPage')) },
      { path: '/admin/audit', element: lazyPage(() => import('@/features/admin/AuditPage')) },
      { path: '/admin/suppliers', element: lazyPage(() => import('@/features/admin/SuppliersPage')) },
      { path: '/admin/banks', element: lazyPage(() => import('@/features/admin/BanksPage')) },
      { path: '/admin/vessels', element: lazyPage(() => import('@/features/admin/VesselsPage')) },
      { path: '/admin/commodities', element: lazyPage(() => import('@/features/admin/CommoditiesPage')) },
      { path: '/admin/ports', element: lazyPage(() => import('@/features/admin/PortsPage')) },
      { path: '/admin/rules', element: lazyPage(() => import('@/features/admin/RulesPage')) },
      { path: '/admin/templates', element: lazyPage(() => import('@/features/admin/TemplatesPage')) },
      { path: '/admin/users', element: lazyPage(() => import('@/features/admin/UsersPage')) },
      { path: '*', element: <NotFound /> },
    ] }],
  },
]);
