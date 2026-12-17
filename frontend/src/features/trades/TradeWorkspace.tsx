// Purpose: one trade from trade confirmation to LC. Header with the trade's facts, a stepper for
// the five steps plus the timeline, and the selected step's panel. The step lives in the URL, and
// switching steps keeps the scroll position near the stepper instead of jumping to the top.
import { lazy, Suspense } from 'react';
import { Link, useNavigate, useParams } from 'react-router';
import { useMailbox, useMasters, useTrade, useUsers } from '@/api';
import { OUT_OF_SYSTEM, STEP_NAMES, tradeValue } from '@/api/domain';
import type { StepNo } from '@/api/types';
import { PageHeader } from '@/components/layout/AppShell';
import { Button } from '@/components/ui/Button';
import { Badge, Callout, Empty, ErrorState, PageSkeleton } from '@/components/ui/display';

import { Menu } from '@/components/ui/overlay';
import { NR, fmt, usd, when } from '@/lib/format';
import { WorkProvider, useWork } from './workspace/context';
import { Stepper } from './workspace/Stepper';
import { Step1 } from './workspace/Step1';
import { Step2 } from './workspace/Step2';
import { Step3 } from './workspace/Step3';
import { Step4 } from './workspace/Step4';
import { Timeline } from './workspace/Timeline';

const Step5 = lazy(() => import('./workspace/Step5'));

function LockedStep({ s }: { s: StepNo }) {
  const { t } = useWork();
  return (
    <Empty icon="lock" title={`${STEP_NAMES[s]} opens after step ${s - 1}`} action={<Link to={`/trades/${t.id}/${t.current}`} className="text-base font-medium text-brand-700 underline">Go to step {t.current}, {STEP_NAMES[t.current]}</Link>}>
      This trade is at step {t.current}. Each step opens when the one before it is approved.
    </Empty>
  );
}

function DoneBanner({ s }: { s: StepNo }) {
  const { t, confirm, act, canEdit } = useWork();
  // Step 5 ends when every LC is issued; nothing to reopen there. Step 4 reopens through its own
  // command, which puts the LC drafts on hold (Q-S4-A07-1).
  const reopen = canEdit && s !== 5 ? (
    <Button size="sm" icon="undo" onClick={() => confirm({
      title: `Reopen ${STEP_NAMES[s].toLowerCase()}?`,
      body: 'Later steps close again and must be approved again. LC drafts already made go on hold and are kept. Nothing already sent to a bank is recalled.',
      confirm: 'Reopen step', reasonLabel: 'Why are you reopening it?', icon: 'undo',
    }, (reason) => act(s === 4 ? { type: 'reopenAllocation', reason } : { type: 'reopenStep', step: s, reason }, `Step ${s} reopened`))}>Reopen</Button>
  ) : undefined;
  return (
    <div className="mb-5">
      <Callout tone="ok" title={`${STEP_NAMES[s]} is complete`} action={reopen}>{t.doneNotes[s]}</Callout>
    </div>
  );
}

function StepBody({ s }: { s: StepNo | 6 }) {
  const { t } = useWork();
  if (s === 6) return <Timeline />;
  if (!t.status[s]) return <LockedStep s={s} />;
  const body = { 1: <Step1 />, 2: <Step2 />, 3: <Step3 />, 4: <Step4 />, 5: <Suspense fallback={<PageSkeleton />}><Step5 /></Suspense> }[s];
  return (
    <>
      {t.status[s] === 'done' && <DoneBanner s={s} />}
      {body}
      <p className="mt-8 border-t border-line pt-4 text-sm text-ink-500">Not part of this system at this step: {OUT_OF_SYSTEM[s]}.</p>
    </>
  );
}

function Header() {
  const { t, m, act, confirm } = useWork();
  const users = useUsers().data ?? [];
  const sup = m.suppliers.find((x) => x.id === t.supplier);
  const com = m.commodities.find((x) => x.id === t.commodity);
  const port = m.ports.find((x) => x.id === t.port);
  // A value not read yet (for example an unreadable TC) shows "Not found yet", never 0 or an empty cell.
  const NF = 'Not found yet';
  const join = (...xs: (string | null | undefined)[]) => xs.filter((x) => x && x.trim()).join(', ');
  const facts: [string, string][] = [
    ['Supplier', sup?.name || t.supplier || NF],
    ['Commodity', join(com?.name, t.origin) || NF],
    ['Quantity', t.qty ? `${fmt(t.qty)} MT, plus or minus ${t.tol}%` : NF],
    ['Price', t.price ? join(`USD ${fmt(t.price)} per MT`, t.basis) : NF],
    ['Value', t.qty && t.price ? usd(tradeValue(t)) : NF],
    ['Discharge', port?.name || NF],
    ['Shipment', t.shipment || NF],
  ];
  const noTc = t.status[1] === 'skipped';
  const broker = t.broker && !/^no broker$/i.test(t.broker.trim()) ? t.broker : null;
  return (
    <PageHeader crumbs={[{ label: 'All trades', to: '/trades' }, { label: t.id }]}
      title={<span className="flex flex-wrap items-center gap-3">{t.id}<Badge tone={t.status[5] === 'done' ? 'ok' : t.needsMe ? 'info' : 'warn'}>{t.status[5] === 'done' ? 'All LCs issued' : t.needsMe ? `Step ${t.current}, needs you` : 'Waiting on others'}</Badge>{t.manual && <Badge tone="neutral">Manual contract</Badge>}</span>}
      description={<>
        {noTc ? <>No trade confirmation.</> : <>TC {t.tc}{t.confirmedBy ? <>, confirmed by {t.confirmedBy}{t.confirmedAt ? <> on {when(t.confirmedAt)}</> : null}</> : t.status[1] === 'done' ? <>, confirmed</> : <>, not confirmed yet</>}.</>}{' '}
        {t.contractStatus === 'confirmed' ? <>Contract {t.contractNo ?? NR}, approved.</> : t.contractStatus === 'received' ? <>{t.contractNo ? <>Contract {t.contractNo} received</> : <>Contract received</>}, not approved yet.</> : <>Contract not received yet.</>}{' '}
        {broker && <>Broker {broker}. </>}Owner {t.owner}.
      </>}
      actions={<Menu trigger={<Button icon="more">More</Button>} items={[
        ...users.filter((u) => u.active && u.name !== t.owner).slice(0, 3).map((u) => ({ label: `Reassign to ${u.name}`, icon: 'users' as const, onClick: () => confirm({ title: `Reassign ${t.id} to ${u.name}?`, body: `${u.name} becomes the owner and sees this trade in My work.`, confirm: 'Reassign' }, () => act({ type: 'reassign', owner: u.name }, `${t.id} reassigned to ${u.name}`)) })),
        { label: 'Open the trade emails', icon: 'mail', onClick: () => window.location.assign('/mailbox') },
      ]} />}>
      <dl className="mt-4 grid grid-cols-[repeat(auto-fit,minmax(9rem,1fr))] gap-x-6 gap-y-3 rounded-lg border border-line bg-surface px-5 py-4">
        {facts.map(([k, v]) => <div key={k} className="min-w-0"><dt className="text-xs text-ink-500">{k}</dt><dd className="mt-0.5 text-base font-medium leading-snug">{v}</dd></div>)}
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
    <Empty icon="search" title={`There is no trade ${id}`} action={<Link to="/trades" className="text-base font-medium text-brand-700 underline">Go to all trades</Link>}>
      Check the trade number, or find the trade by its TC number, contract number or vessel in the search at the top.
    </Empty>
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
        <StepBody s={s} />
      </section>
      {s !== 6 && s < 5 && t.status[s] === 'done' && (
        <div className="mt-6 flex justify-end"><Button variant="primary" iconRight="arrow-right" onClick={() => go((s + 1) as StepNo)}>Go to step {s + 1}, {STEP_NAMES[(s + 1) as StepNo]}</Button></div>
      )}
    </WorkProvider>
  );
}
