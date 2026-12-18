// Purpose: applies one trade command to the mock database, the way the backend will. The step
// commands live in the area modules; this file holds the ones that work on any step, checks the
// user's role first, and sends each command to its handler.
// Errors: throws ApiError with a user-readable message when a rule or the role blocks the command.
import { ApiError, type TradeAction } from '@/api/contract';
import type { Area, StepNo } from '@/api/types';
import { assertReady123, h123 } from './area123';
import { createFinancing, h4, reopenFinancing } from './area4';
import { h5, holdPacks, packsOf } from './area5';
import { STEP_AREA, advance, canEdit, find, log, me, nowStamp, type Handlers } from './state';

const STEP_MSG = { 1: 'Trade confirmation confirmed', 2: 'Contract approved and linked to the trade', 3: 'Vessel approved' } as const;

const generic: Pick<Handlers, 'approveStep' | 'undoApprove' | 'rejectStep' | 'reopenStep' | 'reassign'> = {
  approveStep: (id, a) => {
    const t = find.trade(id)!;
    if (t.status[a.step] !== 'active') throw new ApiError('This step is not open for approval.', 409);
    assertReady123(id, a.step);
    if (a.step === 1) { t.confirmedBy = me().name; t.confirmedAt = nowStamp(); }
    advance(id, a.step, STEP_MSG[a.step] + (a.note ? ` (${a.note})` : ''));
    if (a.step === 3) createFinancing(id);
  },
  undoApprove: (id, a) => {
    const t = find.trade(id)!;
    if (a.step >= 3 && t.status[4] === 'done') throw new ApiError('The allocation is approved. Reopen the step with a reason instead.', 409);
    t.status[a.step] = 'active'; delete t.status[(a.step + 1) as StepNo]; t.current = a.step;
    log(`Undid approval of step ${a.step}`, id);
  },
  /** Leaves the step unconfirmed. No email is sent (Q-P-X20-1). */
  rejectStep: (id, a) => { if (!a.reason.trim()) throw new ApiError('Give a reason.', 400); log(`Left step ${a.step} unconfirmed: ${a.reason}`, id); },
  reopenStep: (id, a) => {
    if (!a.reason.trim()) throw new ApiError('Give a reason.', 400);
    const t = find.trade(id)!;
    for (let s = a.step + 1; s <= 5; s++) delete t.status[s as StepNo];
    t.status[a.step] = 'active'; t.current = a.step;
    if (a.step <= 4) reopenFinancing(id, a.reason);
    if (packsOf(id).length) holdPacks(id, `Step ${a.step} reopened: ${a.reason}`);
    log(`Reopened step ${a.step}: ${a.reason}`, id);
  },
  reassign: (id, a) => { find.trade(id)!.owner = a.owner; log(`Reassigned to ${a.owner}`, id); },
};

const H = { ...generic, ...h123, ...h4, ...h5 } as Partial<Handlers>;

/** The area whose edit right a command needs. */
function areaOf(id: string, a: TradeAction): Area {
  if ('step' in a) return STEP_AREA[a.step];
  const t = a.type;
  if (['addAllocationBank', 'removeAllocationBank', 'setAllocation', 'sendRfq', 'editQuote', 'submitAllocation', 'approveAllocation', 'returnAllocation', 'reopenAllocation'].includes(t)) return 'financing';
  if (['createLc', 'remakeLc', 'editSwift', 'setDeclaration', 'generatePack', 'submitPack', 'approvePack', 'returnPack', 'emailPack', 'recordLc'].includes(t)) return 'lc';
  if (['confirmNominationLink', 'ackCondition', 'rejectVessel', 'acceptPortChange', 'closeVoyage'].includes(t)) return 'vessel';
  if (t === 'reassign') return STEP_AREA[find.trade(id)!.current];
  if ('doc' in a && a.doc === 'q88') return 'vessel';
  return 'trade';
}

export function applyAction(id: string, a: TradeAction) {
  if (!find.trade(id)) throw new ApiError('Trade not found.', 404);
  if (!canEdit(areaOf(id, a))) throw new ApiError('Your role can view this step but not change it.', 403);
  const h = H[a.type] as ((id: string, a: TradeAction) => void) | undefined;
  if (!h) throw new ApiError('This action is not available yet.', 501);
  h(id, a);
}
