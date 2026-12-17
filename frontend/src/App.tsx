// Purpose: every route of the app. Heavy screens (charts, grids, admin) load on demand.
import { lazy, Suspense, type ComponentType } from 'react';
import { createBrowserRouter, Link } from 'react-router';
import { AppShell, PageHeader } from '@/components/layout/AppShell';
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
  return (<>
    <PageHeader title="Page not found" />
    <Empty icon="search" title="This page does not exist" action={<Link className="font-medium text-brand-700 underline" to="/">Go to My work</Link>}>The link may be old, or the item was removed.</Empty>
  </>);
}

export const router = createBrowserRouter([
  {
    element: <AppShell />,
    children: [
      { path: '/', element: <HomePage /> },
      { path: '/mailbox', element: <MailboxPage /> },
      { path: '/trades', element: <TradesPage /> },
      { path: '/trades/:id/:step?', element: <TradeWorkspace /> },
      { path: '/lcs', element: lazyPage(() => import('@/features/lcs/LcRegisterPage')) },
      { path: '/reports', element: lazyPage(() => import('@/features/mis/MisPage')) },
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
    ],
  },
]);
