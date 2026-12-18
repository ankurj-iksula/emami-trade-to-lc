// Purpose: Step 4, financing. The LC lines of finance's plan that belong to this trade, their total against the
// contract quantity, and the funding quote of each line (confirmation, interim funding, RA funding) with the go-ahead
// of finance. The step is open from the start (D33) and completes when the total is within the contract and every LC
// has the go-ahead. When a later change breaks that, the server opens the step again by itself.
// Roles: Trade, Treasury and Finance link and change lines; Treasury and Finance ask the banks, enter quotes and give
// the go-ahead.
// Scope: decisions D31 to D35, D40 to D42.
import { useMemo, useState } from 'react';
import { useNavigate } from 'react-router';
import { useAccess, usePlan } from '@/api';
import { STEP_NAMES } from '@/api/domain';
import type { PlanLine } from '@/api/types';
import { ActionBar } from '@/components/layout/AppShell';
import { Button } from '@/components/ui/Button';
import { Card, CardFooter, CardHeader } from '@/components/ui/Card';
import { Badge, Callout, Empty, StateText } from '@/components/ui/display';
import { Checkbox } from '@/components/ui/form';
import { Drawer } from '@/components/ui/overlay';
import { Table, TBody, Td, TFoot, Th, THead, Tr } from '@/components/ui/table';
import { notify } from '@/components/ui/toast';
import { LineDrawer } from '@/features/plan/LineDrawer';
import { bankName, LineStateText, lineValue, needsLc, payText, qtyText, supplierName } from '@/features/plan/shared';
import { useFit } from '@/features/plan/useFit';
import { cn } from '@/lib/cn';
import { fmt, mt, plural, when } from '@/lib/format';
import { useLookups, useWork } from './context';
import { QuoteCard } from './step4/QuoteCard';

/** One way to link lines, used by the suggestion and by the list to choose from. */
function useLink() {
  const { t } = useWork();
  const fit = useFit();
  const link = (lines: string[], done?: () => void) => fit.send({ type: 'linkLines', trade: t.id, lines }, (p) => { notify(p.message ?? `${plural(lines.length, 'LC line')} linked to ${t.id}.`); done?.(); });
  return { link, busy: fit.busy, dialog: fit.dialog };
}

function Suggested({ lines }: { lines: PlanLine[] }) {
  const { m } = useWork();
  const { link, busy, dialog } = useLink();
  const one = lines.length === 1;
  return (
    <div className="px-5 pt-4">
      <Callout tone="info" icon="link" title={`${plural(lines.length, 'line')} in the LC plan may belong to this trade`}
        action={<Button size="sm" busy={busy} onClick={() => link(lines.map((l) => l.id))}>{one ? 'Link it' : `Link all ${lines.length}`}</Button>}>
        The supplier and the commodity are the same: {lines.map((l) => `${bankName(m, l, true)}, ${l.qty == null ? 'quantity not known yet' : qtyText(l.qty)}, ${l.date ? when(l.date) : 'no LC date'}`).join('; ')}.
      </Callout>
      {dialog}
    </div>
  );
}

/** Choose free lines of the plan for this trade. Lines of the same supplier come first. */
function PickLines({ onClose }: { onClose: () => void }) {
  const { t, m } = useWork();
  const { supplier } = useLookups();
  const plan = usePlan();
  const { link, busy, dialog } = useLink();
  const [open, setOpen] = useState(true);
  const [picked, setPicked] = useState<string[]>([]);
  const close = () => { setOpen(false); setTimeout(onClose, 300); };
  const free = useMemo(() => (plan.data?.lines ?? []).filter((l) => !l.trade && !l.locked).sort((a, b) => Number(b.supplier === t.supplier) - Number(a.supplier === t.supplier)), [plan.data, t.supplier]);
  const flip = (id: string) => setPicked((p) => (p.includes(id) ? p.filter((x) => x !== id) : [...p, id]));
  const other = free.some((l) => picked.includes(l.id) && l.supplier !== t.supplier);
  return (
    <Drawer open={open} onOpenChange={(o) => { if (!o) close(); }} title={`Choose LC lines for ${t.id}`} description={`${supplier.name}, ${mt(t.qty, t.tol)}`}
      footer={<><Button onClick={close}>Cancel</Button><Button variant="primary" busy={busy} disabled={!picked.length || picked.length > 50} onClick={() => link(picked, close)}>{picked.length ? `Add ${plural(picked.length, 'line')}` : 'Add to trade'}</Button></>}>
      {plan.isPending ? <p className="text-base text-ink-600">Loading the LC plan.</p> : !free.length ? <Empty icon="calendar" title="No free line in the LC plan">Every line is already linked to a trade.</Empty> : (
        <ul className="-mx-5 -my-4 divide-y divide-line">{free.map((l) => (
          <li key={l.id}><label className="flex cursor-pointer items-start gap-3 px-5 py-3 hover:bg-surface-2">
            <span className="pt-0.5"><Checkbox checked={picked.includes(l.id)} onChange={() => flip(l.id)} srLabel={`Choose ${l.name}`} /></span>
            <span className="min-w-0 flex-1"><span className="block font-medium">{bankName(m, l)}, {qtyText(l.qty)}</span><span className="block text-sm text-ink-600">{l.name}, {l.date ? when(l.date) : 'no LC date'}, {lineValue(l)}, planned for {supplierName(m, l)}</span></span>
            {l.supplier === t.supplier && !!l.supplier && <Badge tone="ok">Same supplier</Badge>}
          </label></li>))}
        </ul>)}
      {other && <p className="mt-6 text-sm text-warn">A line that was planned for another supplier takes the supplier of this trade.</p>}
      {dialog}
    </Drawer>
  );
}

function LinesCard({ onPick, onOpen, canLink }: { onPick: () => void; onOpen: (id: string) => void; canLink: boolean }) {
  const { t, m } = useWork();
  const plan = usePlan();
  const version = plan.data?.versions.find((v) => v.status === 'inUse')?.no;
  const free = (plan.data?.lines ?? []).some((l) => !l.trade && !l.locked);
  const sum = t.lineTotals;
  const value = t.lines.reduce((s, l) => s + (l.value ?? 0), 0);
  const oneCurrency = new Set(t.lines.map((l) => l.currency)).size <= 1;
  return (
    <Card>
      <CardHeader level={3} title="LCs for this trade" meta={version ? `From finance plan version ${version}` : undefined}
        actions={canLink && t.lines.length > 0 ? <Button size="sm" icon="plus" disabled={!free} title={free ? undefined : 'Every line of the plan is already linked to a trade.'} onClick={onPick}>Add from LC plan</Button> : undefined} />
      {canLink && !sum.ok && t.suggestedLines.length > 0 && <Suggested lines={t.suggestedLines} />}
      {!t.lines.length ? (
        <Empty icon="calendar" title="No LC line is linked to this trade yet" action={canLink && free ? <Button variant="primary" onClick={onPick}>Choose LC lines</Button> : undefined}>
          {plan.data && !plan.data.lines.length ? 'Finance has not sent the LC plan yet. Its lines can be linked here when it arrives.' : 'Choose the lines of the LC plan that belong to this trade.'}
        </Empty>
      ) : (<>
        <div className={cn(canLink && !sum.ok && t.suggestedLines.length > 0 && 'mt-4 border-t border-line')}>
          <Table label="LCs for this trade">
            <THead><Th>LC bank</Th><Th>LC date</Th><Th num>Quantity</Th><Th num>LC value</Th><Th>Payment</Th><Th>Status</Th><Th><span className="sr-only">Change</span></Th></THead>
            <TBody>{t.lines.map((l) => (
                <Tr key={l.id}>
                  <Td label="LC bank" strong><div>{bankName(m, l)}<div className="text-sm font-normal text-ink-500">{l.name}</div></div></Td>
                  <Td label="LC date" className="whitespace-nowrap">{l.date ? when(l.date) : 'Not known yet'}</Td>
                  <Td label="Quantity" num>{qtyText(l.qty)}</Td><Td label="LC value" num>{lineValue(l)}</Td>
                  <Td label="Payment" className="whitespace-nowrap">{payText(l.payment)}</Td>
                  <Td label="Status"><LineStateText line={l} /></Td>
                  <Td className="text-right"><Button size="sm" icon={l.locked ? 'lock' : canLink ? 'edit' : 'eye'} aria-label={`${l.locked || !canLink ? 'View' : 'Change'} ${l.name}`} onClick={() => onOpen(l.id)}>{l.locked || !canLink ? 'View' : 'Change'}</Button></Td>
                </Tr>))}</TBody>
            <TFoot><Td colSpan={2}>Total</Td><Td num className={sum.ok ? 'text-ok' : 'text-bad'}>{fmt(sum.total)} MT</Td><Td num>{oneCurrency ? lineValue({ value, currency: t.lines[0]?.currency ?? 'USD' }) : ''}</Td><Td colSpan={3} className="max-md:hidden!" /></TFoot>
          </Table>
        </div>
        <CardFooter><StateText tone={sum.ok ? 'ok' : 'bad'}>{sum.ok && sum.low != null && sum.high != null ? `The total is within the contract: ${fmt(sum.low)} to ${fmt(sum.high)} MT.` : sum.text ?? 'The total does not fit the contract quantity.'}</StateText></CardFooter>
      </>)}
    </Card>
  );
}

export function Step4() {
  const { t, act, busy, readOnly } = useWork();
  const nav = useNavigate();
  const plan = useAccess('lc_plan');
  const lcView = useAccess('lc').canView;
  const [pick, setPick] = useState(false);
  const [line, setLine] = useState<string | null>(null);
  const done = t.status[4] === 'done', early = t.current < 4;
  const need = t.lines.filter(needsLc);
  return (
    <div className="space-y-6">
      {early && <Callout tone="info">You can prepare the financing now. Step {t.current}, {STEP_NAMES[t.current].toLowerCase()}, can be completed later.</Callout>}
      <LinesCard onPick={() => setPick(true)} onOpen={setLine} canLink={plan.canEdit} />
      {need.length > 0 && <QuoteCard lines={need} />}
      {!done && (
        <ActionBar tone={t.financing.ready ? 'ok' : undefined} status={!t.financing.ready ? t.financing.reasons.join(' ') || 'Link the LC lines of this trade to complete the financing.'
          : early ? `The financing is ready. It can be completed after step ${t.current}, ${STEP_NAMES[t.current].toLowerCase()}.` : 'Every LC has the finance go-ahead. The financing can be completed.'}>
          {lcView && need.length > 0 && <Button onClick={() => nav(`/trades/${t.id}/5`, { preventScrollReset: true })}>Open LC drafts</Button>}
          {!readOnly && !early && <Button variant="primary" icon="check" busy={busy} disabled={!t.financing.ready} onClick={() => act({ type: 'approveStep', step: 4 }, 'The financing is complete')}>Complete financing</Button>}
        </ActionBar>)}
      {pick && <PickLines onClose={() => setPick(false)} />}
      {line && <LineDrawer key={line} id={line} onClose={() => setLine(null)} />}
    </div>
  );
}
