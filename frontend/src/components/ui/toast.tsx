// Purpose: app-wide notifications on Base UI Toast. notify() can carry an Undo action.
// Toasts are announced to screen readers (polite; errors urgent) and reachable with F6.
import { Toast } from '@base-ui/react/toast';
import { cn } from '@/lib/cn';
import { Icon } from './Icon';

export const toastManager = Toast.createToastManager();
type Kind = 'success' | 'warn' | 'error' | 'info';

export function notify(title: string, opts: { kind?: Kind; description?: string; undo?: () => void } = {}) {
  const kind = opts.kind ?? 'success';
  const id: string = toastManager.add({
    title, description: opts.description, type: kind, priority: kind === 'error' ? 'high' : 'low', timeout: opts.undo ? 9000 : 5000,
    actionProps: opts.undo ? { children: 'Undo', onClick: () => { toastManager.close(id); opts.undo!(); } } : undefined,
  });
}

export function notifyError(e: unknown) {
  notify(e instanceof Error ? e.message : 'That did not work. Please try again.', { kind: 'error' });
}

const ICON = { success: 'check', warn: 'alert', error: 'alert', info: 'info' } as const;
const COLOR = { success: 'text-ok', warn: 'text-warn', error: 'text-bad', info: 'text-info' } as const;

function List() {
  const { toasts } = Toast.useToastManager();
  return toasts.map((t) => {
    const k = (t.type ?? 'success') as Kind;
    return (
      <Toast.Root key={t.id} toast={t}
        className="absolute bottom-0 right-0 z-[calc(1000-var(--toast-index))] w-full origin-bottom rounded-lg border border-line bg-surface shadow-(--shadow-pop) transition-[transform,opacity] duration-300 ease-(--ease-out-expo) [transform:translateY(calc(var(--toast-index)*-0.6rem))_scale(calc(1-var(--toast-index)*0.04))] data-expanded:[transform:translateY(calc(var(--toast-offset-y)*-1-var(--toast-index)*0.6rem))] data-starting-style:translate-y-4 data-starting-style:opacity-0 data-ending-style:opacity-0 data-limited:opacity-0">
        <Toast.Content className="flex items-start gap-3 px-4 py-3">
          <Icon name={ICON[k]} className={cn('mt-0.5 size-4.5', COLOR[k])} />
          <div className="min-w-0 flex-1">
            <Toast.Title className="text-base font-medium text-ink-950" />
            <Toast.Description className="mt-0.5 text-sm text-ink-600" />
          </div>
          <Toast.Action className="rounded-md px-2 py-1 text-sm font-semibold text-brand-700 hover:bg-brand-50" />
          <Toast.Close className="grid size-6 place-items-center rounded text-ink-500 hover:bg-surface-3" aria-label="Dismiss"><Icon name="x" className="size-3.5" /></Toast.Close>
        </Toast.Content>
      </Toast.Root>
    );
  });
}

export function Toaster({ children }: { children: React.ReactNode }) {
  return (
    <Toast.Provider toastManager={toastManager} limit={3}>
      {children}
      <ToastHost />
    </Toast.Provider>
  );
}

function ToastHost() {
  return (
    <Toast.Portal>
      <Toast.Viewport className="fixed bottom-20 right-4 z-[60] w-[calc(100vw-2rem)] sm:bottom-6 sm:right-6 sm:w-96"><List /></Toast.Viewport>
    </Toast.Portal>
  );
}
