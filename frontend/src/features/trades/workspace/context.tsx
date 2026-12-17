// Purpose: shared state for one trade's workspace: the trade, masters, thresholds, a single act()
// that sends a TradeAction and reports the result, and a protected confirm() with optional reason.
// Roles: readOnly is true when the step is closed OR the signed-in role may not edit the step's area
// (Q14). roleNote then says why, so every step can show it instead of its buttons.
import { createContext, useContext, useState, type ReactNode } from 'react';
import { useAccess, useTradeAction, type TradeAction } from '@/api';
import type { Area, Masters, Me, StepNo, Thresholds, TradeDetail } from '@/api/types';
import { ConfirmDialog, type ConfirmOptions } from '@/components/ui/overlay';
import { notify, notifyError } from '@/components/ui/toast';

interface Work {
  t: TradeDetail; m: Masters; th: Thresholds; busy: boolean; readOnly: boolean; step: StepNo;
  /** The signed-in user; undefined while loading. */
  me?: Me;
  /** Whether the user's role may edit this step's area, whatever the step's state. */
  canEdit: boolean;
  /** Set when the role is the reason the step is read-only. */
  roleNote?: string;
  act: (a: TradeAction, done?: string, opts?: { undo?: TradeAction; description?: string }) => Promise<boolean>;
  confirm: (o: ConfirmOptions, then: (reason: string) => void) => void;
}

const Ctx = createContext<Work | null>(null);

/** The access area that owns each step (same as the server). */
export const STEP_AREA: Record<StepNo, Area> = { 1: 'trade', 2: 'trade', 3: 'vessel', 4: 'financing', 5: 'lc' };
const ROLE_NOTE: Record<StepNo, string> = {
  1: 'View only for your role. The Trade team confirms trade confirmations.',
  2: 'View only for your role. The Trade team approves contracts.',
  3: 'View only for your role. The Trade and Import and export teams approve vessels.',
  4: 'View only for your role. Only the Treasury and Finance teams can change and approve the allocation.',
  5: 'View only for your role. The Trade and Import and export teams prepare and approve LC drafts.',
};

export function useWork() {
  const w = useContext(Ctx);
  if (!w) throw new Error('useWork must be used inside WorkProvider');
  return w;
}

export function WorkProvider({ t, m, th, step, children }: { t: TradeDetail; m: Masters; th: Thresholds; step: StepNo; children: ReactNode }) {
  const mut = useTradeAction(t.id);
  const [dlg, setDlg] = useState<{ o: ConfirmOptions; then: (r: string) => void } | null>(null);
  const [open, setOpen] = useState(false);

  const act: Work['act'] = async (a, done, opts) => {
    try {
      await mut.mutateAsync(a);
      if (done) notify(done, { description: opts?.description, undo: opts?.undo ? () => { void mut.mutateAsync(opts.undo!).then(() => notify('Undone', { kind: 'info' }), notifyError); } : undefined });
      return true;
    } catch (e) { notifyError(e); return false; }
  };
  const confirm: Work['confirm'] = (o, then) => { setDlg({ o, then }); setOpen(true); };
  const access = useAccess(STEP_AREA[step]);
  const roleNote = access.canEdit ? undefined : ROLE_NOTE[step];
  const readOnly = t.status[step] === 'done' || t.status[step] === 'waiting' || !access.canEdit;

  return (
    <Ctx.Provider value={{ t, m, th, busy: mut.isPending, readOnly, step, act, confirm, me: access.me, canEdit: access.canEdit, roleNote }}>
      {children}
      <ConfirmDialog open={open} onOpenChange={setOpen} opts={dlg?.o ?? null} busy={mut.isPending}
        onConfirm={(r) => { setOpen(false); dlg?.then(r); }} />
    </Ctx.Provider>
  );
}

/** Lookups used by every step. */
export function useLookups() {
  const { t, m } = useWork();
  return {
    supplier: m.suppliers.find((s) => s.id === t.supplier)!,
    commodity: m.commodities.find((c) => c.id === t.commodity)!,
    port: m.ports.find((p) => p.id === t.port)!,
    vessel: m.vessels.find((v) => v.imo === t.vessel),
    bank: (id: string) => m.banks.find((b) => b.id === id)!,
  };
}
