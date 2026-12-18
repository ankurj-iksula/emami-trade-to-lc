// Purpose: overlays on Base UI. Dialog for decisions that must be protected (with an optional
// required reason), Drawer for side tasks (email preview, edit a master row), Menu and Tooltip.
// Focus is trapped inside and returns to the trigger on close; Escape closes.
import { useState, type ReactElement, type ReactNode } from 'react';
import { Dialog as D } from '@base-ui/react/dialog';
import { Drawer as Dr } from '@base-ui/react/drawer';
import { Menu as M } from '@base-ui/react/menu';
import { Tooltip as T } from '@base-ui/react/tooltip';
import { cn } from '@/lib/cn';
import { Button } from './Button';
import { Field, Textarea } from './form';
import { Icon, type IconName } from './Icon';

const backdrop = 'fixed inset-0 z-40 bg-ink-950/35 transition-opacity duration-200 data-ending-style:opacity-0 data-starting-style:opacity-0';

export function Dialog({ open, onOpenChange, title, description, children, footer, size = 'md' }: { open: boolean; onOpenChange: (o: boolean) => void; title: string; description?: ReactNode; children?: ReactNode; footer?: ReactNode; size?: 'md' | 'lg' }) {
  return (
    <D.Root open={open} onOpenChange={onOpenChange}>
      <D.Portal>
        <D.Backdrop className={backdrop} />
        <D.Popup className={cn('fixed left-1/2 top-[12vh] z-50 flex max-h-[76vh] w-[calc(100vw-2rem)] -translate-x-1/2 flex-col rounded-lg border border-line bg-surface shadow-(--shadow-pop) outline-none transition-[opacity,transform] duration-200 ease-(--ease-out-expo) data-ending-style:translate-y-2 data-ending-style:opacity-0 data-starting-style:translate-y-2 data-starting-style:opacity-0', size === 'lg' ? 'max-w-2xl' : 'max-w-lg')}>
          <div className="flex items-start gap-3 border-b border-line px-5 py-4">
            <div className="min-w-0 flex-1">
              <D.Title className="text-lg font-semibold">{title}</D.Title>
              {description && <D.Description className="mt-1 text-base text-ink-600">{description}</D.Description>}
            </div>
            <D.Close className="-mr-1 grid size-8 place-items-center rounded-md text-ink-500 hover:bg-surface-3 hover:text-ink-950" aria-label="Close"><Icon name="x" /></D.Close>
          </div>
          {children && <div className="overflow-y-auto px-5 py-4">{children}</div>}
          {footer && <div className="flex flex-wrap rounded-b-lg justify-end gap-2 border-t border-line bg-surface-2 px-5 py-3">{footer}</div>}
        </D.Popup>
      </D.Portal>
    </D.Root>
  );
}

export interface ConfirmOptions { title: string; body?: ReactNode; confirm: string; reasonLabel?: string; danger?: boolean; icon?: IconName }

/** Confirmation with an optional required reason (stored in the trade log). */
export function ConfirmDialog({ open, onOpenChange, opts, onConfirm, busy }: { open: boolean; onOpenChange: (o: boolean) => void; opts: ConfirmOptions | null; onConfirm: (reason: string) => void; busy?: boolean }) {
  const [reason, setReason] = useState('');
  const [tried, setTried] = useState(false);
  if (!opts) return null;
  const missing = !!opts.reasonLabel && !reason.trim();
  const submit = () => { setTried(true); if (!missing) { onConfirm(reason.trim()); setReason(''); setTried(false); } };
  return (
    <Dialog open={open} onOpenChange={(o) => { onOpenChange(o); if (!o) { setReason(''); setTried(false); } }} title={opts.title} description={opts.body}
      footer={<><D.Close render={<Button />}>Cancel</D.Close><Button variant={opts.danger ? 'dangerSolid' : 'primary'} icon={opts.icon} busy={busy} onClick={submit}>{opts.confirm}</Button></>}>
      {opts.reasonLabel && (
        <Field label={opts.reasonLabel} error={tried && missing ? 'Please enter a reason. It is saved in the trade log.' : undefined} hint="Saved in the trade log with your name and the time.">
          {(id, d) => <Textarea id={id} aria-describedby={d} value={reason} invalid={tried && missing} onChange={(e) => setReason(e.target.value)} autoFocus />}
        </Field>
      )}
    </Dialog>
  );
}

export function Drawer({ open, onOpenChange, title, description, children, footer }: { open: boolean; onOpenChange: (o: boolean) => void; title: string; description?: ReactNode; children: ReactNode; footer?: ReactNode }) {
  return (
    <Dr.Root open={open} onOpenChange={onOpenChange} swipeDirection="right">
      <Dr.Portal>
        <Dr.Backdrop className={backdrop} />
        <Dr.Viewport className="fixed inset-0 z-50 flex justify-end">
          <Dr.Popup className="flex h-full w-full max-w-xl flex-col border-l border-line bg-surface shadow-(--shadow-pop) outline-none transition-transform duration-300 ease-(--ease-out-expo) [transform:translateX(var(--drawer-swipe-movement-x))] data-ending-style:translate-x-full data-starting-style:translate-x-full">
            <div className="flex items-start gap-3 border-b border-line px-5 py-4">
              <div className="min-w-0 flex-1">
                <Dr.Title className="text-lg font-semibold">{title}</Dr.Title>
                {description && <Dr.Description className="mt-1 text-base text-ink-600">{description}</Dr.Description>}
              </div>
              <Dr.Close className="-mr-1 grid size-8 place-items-center rounded-md text-ink-500 hover:bg-surface-3 hover:text-ink-950" aria-label="Close"><Icon name="x" /></Dr.Close>
            </div>
            <Dr.Content className="flex-1 overflow-y-auto px-5 py-4">{children}</Dr.Content>
            {footer && <div className="flex flex-wrap justify-end gap-2 border-t border-line bg-surface-2 px-5 py-3">{footer}</div>}
          </Dr.Popup>
        </Dr.Viewport>
      </Dr.Portal>
    </Dr.Root>
  );
}

export function Menu({ trigger, items, align = 'end' }: { trigger: ReactElement; items: { label: string; icon?: IconName; onClick: () => void; danger?: boolean; disabled?: boolean }[]; align?: 'start' | 'end' }) {
  return (
    <M.Root>
      <M.Trigger render={trigger} />
      <M.Portal>
        <M.Positioner className="z-50 outline-none" sideOffset={6} align={align}>
          <M.Popup className="min-w-48 origin-(--transform-origin) rounded-lg border border-line bg-surface p-1 shadow-(--shadow-pop) outline-none transition-[opacity,scale] duration-150 data-ending-style:scale-95 data-ending-style:opacity-0 data-starting-style:scale-95 data-starting-style:opacity-0">
            {items.map((it) => (
              <M.Item key={it.label} onClick={it.onClick} disabled={it.disabled} className={cn('flex cursor-default items-center gap-2 rounded-md px-2.5 py-2 text-base outline-none select-none data-highlighted:bg-surface-3 data-disabled:text-ink-400', it.danger && 'text-bad')}>
                {it.icon && <Icon name={it.icon} className="text-ink-500" />}{it.label}
              </M.Item>
            ))}
          </M.Popup>
        </M.Positioner>
      </M.Portal>
    </M.Root>
  );
}

export function Tip({ content, children }: { content: ReactNode; children: ReactElement }) {
  return (
    <T.Root>
      <T.Trigger render={children} />
      <T.Portal>
        <T.Positioner sideOffset={6} className="z-50">
          <T.Popup className="max-w-xs rounded-md bg-ink-950 px-2.5 py-1.5 text-sm text-white shadow-(--shadow-pop) transition-opacity duration-150 data-ending-style:opacity-0 data-starting-style:opacity-0">{content}</T.Popup>
        </T.Positioner>
      </T.Portal>
    </T.Root>
  );
}

export const TooltipProvider = T.Provider;

/** Why the main button of a drawer did nothing. It stands in the footer, so it is in view however long the drawer is. */
export const FooterError = ({ children }: { children?: ReactNode }) => (children ? <p role="alert" className="basis-full text-right text-base text-bad">{children}</p> : null);
