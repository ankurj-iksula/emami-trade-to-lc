// Purpose: sends an LC plan command that moves an LC line or its funding quote. When the quote was approved for other
// values, or would replace another quote, the server refuses and says why. This shows them, and sends the command again when the user agrees.
// Roles: after a move by finance or treasury the quote stays approved. After one by the Trade team finance gives the
// go-ahead again.
// Scope: decision D42.
import { useState, type ReactNode } from 'react';
import { ApiError, useAccess, usePlanAction, type PlanAction } from '@/api';
import type { Plan } from '@/api/types';
import { ConfirmDialog } from '@/components/ui/overlay';
import { notifyError } from '@/components/ui/toast';

type Move = Extract<PlanAction, { type: 'changeLine' | 'linkLines' | 'moveQuote' }>;
type Done = (p: Plan & { message?: string }) => void;

/** send() runs the command; put dialog anywhere in the screen. */
export function useFit(): { send: (a: Move, done: Done) => void; busy: boolean; dialog: ReactNode } {
  const act = usePlanAction();
  const approves = useAccess('go_ahead').canEdit;
  const [ask, setAsk] = useState<{ a: Move; done: Done; text: string } | null>(null);
  const [open, setOpen] = useState(false);
  const send = (a: Move, done: Done) => act.mutate(a, {
    onSuccess: done,
    onError: (e) => { if (e instanceof ApiError && e.code === 'QUOTE_DIFFERS' && !a.confirm) { setAsk({ a, done, text: e.message }); setOpen(true); } else notifyError(e); },
  });
  const dialog = (
    <ConfirmDialog open={open} onOpenChange={setOpen} busy={act.isPending}
      opts={ask && { title: 'Please check the funding quote', confirm: 'Continue', icon: 'check',
        body: <><span className="block whitespace-pre-line">{ask.text}</span><span className="mt-2 block">{approves ? 'The quote stays approved if you continue.' : 'If you continue, finance must give the go-ahead again.'}</span></> }}
      onConfirm={() => { setOpen(false); if (ask) send({ ...ask.a, confirm: true }, ask.done); }} />
  );
  return { send, busy: act.isPending, dialog };
}
