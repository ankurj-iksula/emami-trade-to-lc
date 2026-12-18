// Purpose: My work. Leads with what needs the signed-in user's role today (needsMe is worked out from
// the role's edit rights on the trade's current step), then the open financing for Treasury and
// Finance, where every trade sits in the five steps, the LCs by status and recent activity.
// Every row opens the exact record.
import { useQueries } from '@tanstack/react-query';
import { clock } from '@/lib/clock';
import { Link, useNavigate } from 'react-router';
import { api, keys, useAccess, useAudit, useLcs, useMails, useMasters, useMe, usePlan, useTrades } from '@/api';
import { byRef, tradeValue } from '@/api/domain';
import { STEP_NAMES } from '@/api/domain';
import type { LcStatus, StepNo, Trade, TradeDetail } from '@/api/types';
import { PageHeader } from '@/components/layout/AppShell';
import { Button } from '@/components/ui/Button';
import { Card, CardBody, CardHeader } from '@/components/ui/Card';
import { Badge, Empty, ErrorState, PageSkeleton, Skeleton } from '@/components/ui/display';
import { Icon, type IconName } from '@/components/ui/Icon';
import { cn } from '@/lib/cn';
import { fmt, mt, plural, usdM, when } from '@/lib/format';
import { STEP_AREA } from '@/features/trades/workspace/context';
import { needsLc } from '@/features/plan/shared';
import { tradeText, useTradeNames } from '@/features/trades/TradeRef';

const STEP_ICON: Record<StepNo, IconName> = { 1: 'file', 2: 'file-check', 3: 'ship', 4: 'coins', 5: 'bank' };
const greeting = () => { const h = clock().getHours(); return h < 12 ? 'Good morning' : h < 17 ? 'Good afternoon' : 'Good evening'; };

/** Trades whose current step the user's role may act on: open now (needsMe) or waiting on a counterparty. */
function useMyTrades(trades: Trade[]) {
  const me = useMe().data;
  return trades.filter((t) => t.needsMe || (t.status[t.current] === 'waiting' && me?.access[STEP_AREA[t.current]] === 'edit'));
}

function StepFlow({ trades }: { trades: Trade[] }) {
  const nav = useNavigate();
  const open = trades.filter((t) => t.status[5] !== 'done');
  return (
    <Card>
      <CardHeader title="Trades by step" meta={`${plural(open.length, 'trade')} in progress`} actions={<Link to="/trades" className="text-sm font-medium text-brand-700 hover:underline">All trades</Link>} />
      <ol className="grid grid-cols-1 sm:grid-cols-5">
        {([1, 2, 3, 4, 5] as StepNo[]).map((s) => {
          const here = open.filter((t) => t.current === s);
          const mine = here.filter((t) => t.needsMe).length;
          const waiting = here.filter((t) => t.status[s] === 'waiting').length;
          return (
            <li key={s} className="border-line max-sm:border-b sm:border-r sm:last:border-r-0">
              <button type="button" onClick={() => nav(`/trades?step=${s}`)} className="group flex h-full w-full flex-col gap-1 px-5 py-4 text-left transition-colors hover:bg-surface-2">
                <span className="num text-xl font-semibold">{here.length}</span>
                <span className="flex items-start gap-2 text-sm leading-snug text-ink-600 sm:min-h-10"><span className="num grid size-5 shrink-0 place-items-center rounded-full bg-surface-3 text-xs font-semibold text-ink-800">{s}</span><span className="line-clamp-2 min-w-0">{STEP_NAMES[s]}</span></span>
                <span className={cn('text-sm', mine ? 'font-medium text-brand-700' : 'text-ink-500')}>{mine ? `${mine} need${mine === 1 ? 's' : ''} you` : waiting ? `${waiting} waiting on others` : here.length ? 'Not for your role' : 'Nothing open'}</span>
              </button>
            </li>
          );
        })}
      </ol>
    </Card>
  );
}

function ActionList({ trades }: { trades: Trade[] }) {
  const m = useMasters().data;
  const me = useMe().data;
  const list = [...useMyTrades(trades)].sort((a, b) => b.current - a.current);
  return (
    <Card aria-labelledby="needs">
      <CardHeader id="needs" title="Needs your action" meta={me ? `For your role: ${me.role}` : undefined} />
      {list.length === 0 ? <Empty icon="check" title="Nothing is waiting for you">Trades appear here when they reach a step your role works on.</Empty> : (
        <ul>
          {list.map((t) => {
            const waiting = t.status[t.current] === 'waiting';
            return (
              <li key={t.id} className="border-b border-line last:border-b-0">
                <Link to={`/trades/${t.id}/${t.current}`} className="flex items-center gap-4 px-5 py-3 transition-colors hover:bg-surface-2">
                  <span className={cn('grid size-9 shrink-0 place-items-center rounded-lg', waiting ? 'bg-warn-soft text-warn' : 'bg-brand-50 text-brand-700')}><Icon name={waiting ? 'clock' : STEP_ICON[t.current]} className="size-4.5" /></span>
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-base font-medium">{[tradeText(t), byRef(m?.suppliers ?? [], t.supplier)?.short ?? t.supplier, [((c) => c?.code || c?.name || t.commodity)(byRef(m?.commodities ?? [], t.commodity)), t.qty && `${fmt(t.qty)} MT`].filter(Boolean).join(' '), !t.qty && 'quantity not found yet'].filter(Boolean).join(', ')}</span>
                    <span className="block truncate text-sm text-ink-600">{t.next}</span>
                  </span>
                  <span className="text-right max-sm:hidden"><span className="block text-xs text-ink-500">{waiting ? 'Waiting' : `Step ${t.current}`}</span>{tradeValue(t) > 0 ? <span className="num block whitespace-nowrap text-sm font-medium">{usdM(tradeValue(t))}</span> : <span className="block text-sm text-ink-500">Not found yet</span>}</span>
                  <Icon name="chevron" className="text-ink-400" />
                </Link>
              </li>
            );
          })}
        </ul>
      )}
    </Card>
  );
}

/** Where the financing of a trade stands: what is missing first, then the quotes and go-aheads. */
function financeState(d: TradeDetail): { text: string; tone: 'info' | 'warn' | 'ok' | 'neutral' } {
  const need = d.lines.filter(needsLc);
  if (!d.lines.length) return { text: d.suggestedLines.length ? `${plural(d.suggestedLines.length, 'LC line')} may belong to it` : 'No LC line is linked yet', tone: 'neutral' };
  if (!d.lineTotals.ok) return { text: 'The LC quantity does not fit the contract', tone: 'warn' };
  const go = need.filter((l) => l.quote && !l.quote.goAhead).length, wait = need.filter((l) => !l.quote).length;
  if (go) return { text: `${plural(go, 'LC')} ${go === 1 ? 'needs' : 'need'} the go-ahead`, tone: 'warn' };
  if (wait) return { text: `${plural(wait, 'LC')} without a quote`, tone: 'info' };
  return { text: d.current < 4 ? `Ready, waits for step ${d.current}` : 'Ready to complete', tone: 'ok' };
}

/** Treasury and Finance: every trade whose financing is open, at any step, with where it stands (D33). */
function FinancingOpen({ trades }: { trades: Trade[] }) {
  const open = trades.filter((t) => t.status[4] !== 'done' && t.status[5] !== 'done').sort((a, b) => b.current - a.current);
  const list = open.slice(0, 8);
  const details = useQueries({ queries: list.map((t) => ({ queryKey: keys.trade(t.id), queryFn: () => api.trade(t.id) })) });
  return (
    <Card>
      <CardHeader title="Financing to prepare" meta={open.length > list.length ? `${list.length} of ${plural(open.length, 'trade')}` : undefined} actions={<Link to="/plan" className="text-sm font-medium text-brand-700 hover:underline">Open LC plan</Link>} />
      {list.length === 0 ? <Empty icon="coins" title="No financing is open">A trade appears here until every LC of it has the finance go-ahead.</Empty> : (
        <ul>{list.map((t, i) => {
          const d = details[i]?.data;
          const s = d ? financeState(d) : null;
          return (
            <li key={t.id} className="border-b border-line last:border-b-0">
              <Link to={`/trades/${t.id}/4`} className="flex items-center gap-4 px-5 py-3 transition-colors hover:bg-surface-2">
                <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-brand-50 text-brand-700"><Icon name="coins" className="size-4.5" /></span>
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-base font-medium">{tradeText(t)}{t.contractNo ? `, contract ${t.contractNo}` : ''}</span>
                  {s ? <span className="mt-1 block"><Badge tone={s.tone}>{s.text}</Badge></span> : details[i]?.isError ? <span className="block text-sm text-bad">The financing of this trade could not be loaded.</span> : <Skeleton className="mt-1 h-5 w-48" />}
                </span>
                <span className="num whitespace-nowrap text-sm text-ink-600 max-sm:hidden">{t.qty ? mt(t.qty) : 'Not found yet'}</span>
                <Icon name="chevron" className="text-ink-400" />
              </Link>
            </li>);
        })}</ul>
      )}
    </Card>
  );
}

/** Finance changed the plan: the open questions and the LC lines that are not linked to a trade. */
function PlanCard() {
  const plan = usePlan();
  if (!plan.allowed || !plan.data || !plan.data.lines.length) return null;
  const asks = plan.data.openQuestions, free = plan.data.lines.filter((l) => l.state === 'free').length;
  const row = 'flex items-center justify-between gap-3 px-5 py-3 text-base hover:bg-surface-2';
  return (
    <Card>
      <CardHeader title="LC plan" />
      <div className="divide-y divide-line">
        <Link to="/plan?tab=changes" className={row}><span>Changes that need an answer</span><span className={cn('num text-sm', asks ? 'font-semibold text-warn' : 'text-ink-600')}>{asks}</span></Link>
        <Link to="/plan?group=free" className={row}><span>LC lines not linked to a trade</span><span className="num text-sm text-ink-600">{free}</span></Link>
      </div>
    </Card>
  );
}

const LC_STATUSES: LcStatus[] = ['Draft', 'Submitted for approval', 'Approved', 'Given to bank', 'Issued'];
function LcsByStatus() {
  const lcs = useLcs();
  const all = lcs.data ?? [];
  // A draft on hold or cancelled is in no status count; each has its own line.
  const live = all.filter((l) => !l.cancelled && !l.onHold);
  const marked = ([['On hold', all.filter((l) => l.onHold && !l.cancelled)], ['Cancelled', all.filter((l) => l.cancelled)]] as const).filter(([, xs]) => xs.length > 0);
  return (
    <Card>
      <CardHeader title="LCs by status" />
      {lcs.isPending ? <CardBody><Skeleton className="h-24" /></CardBody> : lcs.isError ? <ErrorState error={lcs.error} onRetry={() => lcs.refetch()} /> : all.length === 0 ? <Empty icon="bank" title="No LC yet">An LC draft appears here when a line of the LC plan is linked to a trade.</Empty> : (
        <dl className="divide-y divide-line">
          {LC_STATUSES.map((s) => { const xs = live.filter((l) => l.status === s); return (
            <div key={s} className="flex items-center justify-between gap-3 px-5 py-3">
              <dt className="text-base">{s}</dt>
              <dd className="num text-sm text-ink-600">{plural(xs.length, 'LC')}{xs.length > 0 && `, ${usdM(xs.reduce((n, l) => n + l.amount, 0))}`}</dd>
            </div>); })}
          {marked.map(([name, xs]) => (
            <div key={name} className="flex items-center justify-between gap-3 px-5 py-3 text-ink-600">
              <dt className="text-base">{name}</dt><dd className="num text-sm">{plural(xs.length, 'LC')}</dd>
            </div>))}
        </dl>
      )}
      <div className="border-t border-line px-5 py-3"><Link to="/lcs" className="inline-flex items-center gap-1 text-sm font-medium text-brand-700 hover:underline">Open LC register<Icon name="arrow-right" className="size-3.5" /></Link></div>
    </Card>
  );
}

function Activity() {
  const audit = useAudit();
  const names = useTradeNames();
  // The audit log is for the Audit team and administrators; other roles see each trade's own history.
  if (!audit.allowed) return null;
  const items = (audit.data ?? []).slice(0, 6);
  return (
    <Card>
      <CardHeader title="Recent activity" />
      <CardBody className="space-y-3">
        {audit.isPending ? <Skeleton className="h-24" /> : items.length === 0 ? <p className="text-base text-ink-600">No activity recorded yet.</p> : items.map((a, i) => (
          <div key={i} className="flex gap-3 text-sm">
            <span className="mt-1.5 size-1.5 shrink-0 rounded-full bg-ink-400" aria-hidden="true" />
            <div className="min-w-0"><div className="text-ink-800"><span className="font-medium text-ink-950">{a.who}</span>: {a.what}</div><div className="text-xs text-ink-500">{when(a.t)}{/^T-\d+$/.test(a.ref) && <>, <Link className="text-brand-700 hover:underline" to={`/trades/${a.ref}/6`}>{names.text(a.ref)}</Link></>}</div></div>
          </div>
        ))}
      </CardBody>
    </Card>
  );
}

export function HomePage() {
  const me = useMe().data;
  const trades = useTrades();
  const mails = useMails().data ?? [];
  const fin = useAccess('financing').canEdit;
  const mailbox = useAccess('mailbox').canEdit;
  const nav = useNavigate();
  const mine = useMyTrades(trades.data ?? []).length;
  if (trades.isPending) return <PageSkeleton />;
  if (trades.isError) return <ErrorState error={trades.error} onRetry={() => trades.refetch()} />;
  const list = trades.data;
  const newMail = mails.filter((m) => m.box === 'in' && m.state === 'new').length;
  return (
    <>
      <PageHeader title="My work"
        description={<>{me ? `${greeting()}, ${me.name}. ` : ''}You have <strong className="text-ink-950">{plural(mine, 'trade')}</strong> waiting for your action{mailbox && <> and <strong className="text-ink-950">{plural(newMail, 'new email')}</strong> in the trade mailbox</>}.</>}
        actions={mailbox && <Button icon="mail" onClick={() => nav('/mailbox')}>Open mailbox</Button>} />
      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_380px]">
        <div className="min-w-0 space-y-6">
          <ActionList trades={list} />
          {fin && <FinancingOpen trades={list} />}
          <StepFlow trades={list} />
        </div>
        <div className="min-w-0 space-y-6"><PlanCard /><LcsByStatus /><Activity /></div>
      </div>
    </>
  );
}
