// Purpose: entry for the test setup: the same app on test data, with a "Sign in as" menu to check
// what each role sees and the two-person approvals.
import './clock';
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { QueryClient, QueryClientProvider, useQueryClient } from '@tanstack/react-query';
import { RouterProvider } from 'react-router';
import { useMe } from '@/api';
import { Menu, TooltipProvider } from '@/components/ui/overlay';
import { Toaster } from '@/components/ui/toast';
import { router } from '@/App';
import '@/styles/theme.css';
import { signInAs, testUsers } from './data/adapter';

const queryClient = new QueryClient({ defaultOptions: { queries: { staleTime: 15_000, refetchOnWindowFocus: true } } });

function SignInAs() {
  const qc = useQueryClient();
  const me = useMe().data;
  return (
    <div className="fixed top-4 right-96 z-30 max-md:hidden">
      <Menu align="end" trigger={<button type="button" className="h-8 rounded-md border border-line bg-surface px-2 text-sm font-medium">Sign in as</button>}
        items={testUsers().map((u) => ({
          label: `${u.name} (${u.role})${u.id === me?.id ? ', signed in' : ''}`,
          onClick: () => { signInAs(u.id); void qc.invalidateQueries(); },
        }))} />
    </div>
  );
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <TooltipProvider delay={300}>
        <Toaster>
          <RouterProvider router={router} />
          <SignInAs />
        </Toaster>
      </TooltipProvider>
    </QueryClientProvider>
  </StrictMode>,
);
