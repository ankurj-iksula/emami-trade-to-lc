// Purpose: one trade from trade confirmation to LC. Header with the trade's facts, a stepper for
// the five steps plus the timeline, and the selected step's panel. The step lives in the URL, and
// switching steps keeps the scroll position near the stepper instead of jumping to the top.
import { lazy, Suspense } from 'react';
import { useNavigate, useParams } from 'react-router';
import { useMailbox, useMasters, useTrade, useUsers } from '@/api';
import { byRef, OUT_OF_SYSTEM, STEP_NAMES, tradeValue } from '@/api/domain';
import type { StepNo, TradeDetail } from '@/api/types';
import { ActionBar, PageHeader } from '@/components/layout/AppShell';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Badge, Callout, Empty, ErrorState, PageSkeleton } from '@/components/ui/display';

import { Menu } from '@/components/ui/overlay';
import { NF, NR, fmt, mt, usd, when } from '@/lib/format';
import { WorkProvider, useWork } from './workspace/context';
import { tcText } from './TradeRef';
import { Stepper } from './workspace/Stepper';
import { Step1 } from './workspace/Step1';
import { Step2 } from './workspace/Step2';
import { Step3 } from './workspace/Step3';
import { Step4 } from './workspace/Step4';
import { SupplierLink } from './workspace/SupplierLink';
import { Timeline } from './workspace/Timeline';

const Step5 = lazy(() => import('./workspace/Step5'));

function LockedStep({ s }: { s: StepNo }) {
  const { t } = useWork();
  const nav = useNavigate();
  return (
    <Empty icon="lock" title={`${STEP_NAMES[s]} opens after step ${s - 1}`} action={<Button variant="primary" iconRight="arrow-right" onClick={() => nav(`/trades/${t.id}/${t.current}`, { preventScrollReset: true })}>Go to step {t.current}, {STEP_NAMES[t.current]}</Button>}>
      This trade is at step {t.current}. Each of the first three steps opens when the one before it is approved.
    </Empty>
  );
}

/** Step 4 stays complete when an LC line changes later, but the changed line needs a new go-ahead. Older trades have no lines. */
const openAgain = (t: TradeDetail, s: StepNo) => s === 4 && t.lines.length > 0 && !t.financing.ready;

function DoneBanner({ s }: { s: StepNo }) {
  const { t, confirm, act, canEdit } = useWork();
  // Steps 4 and 5 follow the LC lines, so only the first three have a button.
  const reopen = canEdit && s < 4 ? (
    <Button size="sm" icon="undo" onClick={() => confirm({
      title: `Reopen ${STEP_NAMES[s].toLowerCase()}?`,
      body: 'Later steps close again and must be approved again. The LC lines and the quotes stay. LC documents that are not with the bank yet must be made again.',
      confirm: 'Reopen step', reasonLabel: 'Why are you reopening it?', icon: 'undo',
    }, (reason) => act({ type: 'reopenStep', step: s, reason }, `Step ${s} reopened`))}>Reopen</Button>
  ) : undefined;
  if (openAgain(t, s)) return (
    <div className="mb-6">
      <Callout tone="warn" title="The LC plan changed after the financing was completed">{t.financing.reasons.join(' ')}</Callout>
    </div>
  );
  return (
    <div className="mb-6">
      <Callout tone="ok" title={`${STEP_NAMES[s]} is complete`} action={reopen}>{t.doneNotes[s]}</Callout>
    </div>
  );
}

function StepBody({ s }: { s: StepNo | 6 }) {
  const { t } = useWork();
  if (s === 6) return <Timeline />;
  // Vessel details can be checked as soon as a nomination arrives, before the contract is approved.
  // Financing and the LC applications do not wait for the steps before them (D33).
  const early = s > 3 || (s === 3 && t.nominations.length > 0);
  if (!t.status[s] && !early) return <LockedStep s={s} />;
  const body = { 1: <Step1 />, 2: <Step2 />, 3: <Step3 />, 4: <Step4 />, 5: <Suspense fallback={<PageSkeleton />}><Step5 /></Suspense> }[s];
  return (
    <>
      {t.status[s] === 'done' && <DoneBanner s={s} />}
      {body}
      <p className="mt-6 text-xs text-ink-500">Not part of this system at this step: {OUT_OF_SYSTEM[s]}.</p>
    </>
  );
}

function Header() {
  const { t, m, act, confirm } = useWork();
  const users = useUsers().data ?? [];
  const sup = byRef(m.suppliers, t.supplier);
  const com = byRef(m.commodities, t.commodity);
  const port = byRef(m.ports, t.port);
  // A value not read yet (for example an unreadable TC) shows "Not found yet", never 0 or an empty cell.
  const join = (...xs: (string | null | undefined)[]) => xs.filter((x) => x && x.trim()).join(', ');
  const facts: [string, string][] = [
    ['Supplier', sup?.name || t.supplier || NF],
    ['Commodity', join(com?.name ?? t.commodity, t.origin) || NF],
    ['Quantity', mt(t.qty, t.tol)],
    ['Price', t.price ? join(`USD ${fmt(t.price)} per MT`, t.basis) : NF],
    ['Value', t.qty && t.price ? usd(tradeValue(t)) : NF],
    ['Discharge', port?.name || t.port || NF],
    ['Shipment', t.shipment || NF],
  ];
  const noTc = t.status[1] === 'skipped';
  const tc = noTc ? '' : tcText(t.tc);
  const broker = t.broker && !/^no broker$/i.test(t.broker.trim()) ? t.broker : null;
  const nav = useNavigate();
  // One line: where the TC and the contract stand, the broker and the owner.
  const line = [
    noTc ? 'No trade confirmation' : `${tc} ${t.confirmedBy ? `confirmed by ${t.confirmedBy}${t.confirmedAt ? ` on ${when(t.confirmedAt)}` : ''}` : t.status[1] === 'done' ? 'confirmed' : 'not confirmed yet'}`,
    t.contractStatus === 'confirmed' ? `contract ${t.contractNo ?? NR} approved` : t.contractStatus === 'received' ? `${t.contractNo ? `contract ${t.contractNo}` : 'contract'} received, not approved yet` : 'contract not received yet',
    broker && `broker ${broker}`, t.owner && `owner ${t.owner}`,
  ].filter(Boolean).join(', ').replace(/^./, (c) => c.toUpperCase());
  const reassign = users.filter((u) => u.active && u.name !== t.owner).slice(0, 3).map((u) => ({ label: `Reassign to ${u.name}`, icon: 'users' as const, onClick: () => confirm({ title: `Reassign ${t.id} to ${u.name}?`, body: `${u.name} becomes the owner and sees this trade in My work.`, confirm: 'Reassign' }, () => act({ type: 'reassign', owner: u.name }, `${t.id} reassigned to ${u.name}`)) }));
  return (
    <PageHeader crumbs={[{ label: 'All trades', to: '/trades' }, { label: tc ? `${t.id}, ${tc}` : t.id }]}
      title={<span className="flex flex-wrap items-center gap-3">{t.id}{tc && <span className="text-lg font-medium text-ink-600">{tc}</span>}<Badge tone={t.status[5] === 'done' ? 'ok' : t.needsMe ? 'info' : 'neutral'}>{t.status[5] === 'done' ? 'All LCs issued' : t.needsMe ? `Step ${t.current}, needs you` : 'Waiting on others'}</Badge>{t.manual && <Badge tone="neutral">Manual contract</Badge>}</span>}
      actions={reassign.length
        ? <Menu trigger={<Button icon="more">More</Button>} items={[...reassign, { label: 'Open the trade emails', icon: 'mail', onClick: () => nav('/mailbox') }]} />
        : <Button icon="mail" onClick={() => nav('/mailbox')}>Trade emails</Button>}>
      <p className="mt-1.5 text-sm text-ink-600 md:truncate" title={line}>{line}</p>
      <dl className="mt-4 grid grid-cols-2 gap-x-5 gap-y-3 rounded-lg border border-line bg-surface px-5 py-3 shadow-(--shadow-card) md:grid-cols-4 xl:grid-cols-[1.1fr_2.15fr_1.1fr_1.15fr_0.95fr_1.05fr_1.25fr]">
        {facts.map(([k, v]) => <div key={k} className="min-w-0"><dt className="text-xs text-ink-500">{k}</dt><dd className={`mt-0.5 break-words text-base font-medium leading-snug ${k === 'Value' || k === 'Quantity' ? 'num whitespace-nowrap' : ''}`} title={v}>{v}</dd></div>)}
      </dl>
    </PageHeader>
  );
}

export function TradeWorkspace() {
  const { id = '', step } = useParams();
  const nav = useNavigate();
  const q = useTrade(id);
  const m = useMasters().data;
  const th = useMailbox().data?.thresholds;
  if (q.isPending || !m || !th) return <PageSkeleton />;
  if (q.isError && (q.error as { status?: number }).status === 404) return (
    <Card><Empty icon="search" title={`There is no trade ${id}`} action={<Button variant="primary" onClick={() => nav('/trades')}>Go to all trades</Button>}>
      Check the trade number, or find the trade by its TC number, contract number or vessel in the search at the top.
    </Empty></Card>
  );
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const t = q.data;
  const s = (Number(step) || t.current) as StepNo | 6;
  const go = (n: StepNo | 6) => nav(`/trades/${t.id}/${n}`, { preventScrollReset: true, replace: true });
  return (
    <WorkProvider t={t} m={m} th={th} step={(s === 6 ? t.current : s) as StepNo}>
      <Header />
      <Stepper active={s} onSelect={go} />
      <section className="mt-6">
        <h2 className="sr-only">{s === 6 ? 'Timeline' : `Step ${s}, ${STEP_NAMES[s]}`}</h2>
        {s !== 6 && <SupplierLink />}
        <StepBody s={s} />
      </section>
      {s !== 6 && s < 5 && t.status[s] === 'done' && (
        <ActionBar tone={openAgain(t, s) ? undefined : 'ok'} status={openAgain(t, s) ? t.financing.reasons.join(' ') : `${STEP_NAMES[s]} is complete.`}>
          <Button variant="primary" iconRight="arrow-right" onClick={() => go((s + 1) as StepNo)}>Go to step {s + 1}, {STEP_NAMES[(s + 1) as StepNo]}</Button>
        </ActionBar>
      )}
    </WorkProvider>
  );
}
