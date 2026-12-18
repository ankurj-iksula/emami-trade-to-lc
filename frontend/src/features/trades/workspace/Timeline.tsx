// Purpose: the trade's history: the date each lifecycle stage was passed (taken from the audit trail,
// as MIS shows them, S6-W05 and Q-S6-F17-1), the trade's documents, the LC lines with their
// funding quotes, and the full trade log with the old and new value of every edit (S1-W05, S5-W05, S4-A08).
// No cost estimate and no ranking of banks: the BRD gives no formula (Q-S4-A05-1).
import { useMis } from '@/api';
import { STEP_NAMES } from '@/api/domain';
import type { DocumentKind, MisRow, StepNo } from '@/api/types';
import { Card, CardBody, CardHeader } from '@/components/ui/Card';
import { Icon } from '@/components/ui/Icon';
import { Skeleton } from '@/components/ui/display';
import { OpenFile } from '@/components/ui/files';
import { cn } from '@/lib/cn';
import { bankName, lineValue, LineStateText, PARTS, qtyText } from '@/features/plan/shared';
import { plural, when } from '@/lib/format';
import { useWork } from './context';

type DateKey = keyof MisRow['dates'];
const STAGE_DATES: [DateKey, string][] = [
  ['tcReceived', 'Trade confirmation email received'], ['tcConfirmed', 'Trade confirmation confirmed'], ['contractConfirmed', 'Contract confirmed'],
  ['vesselApproved', 'Vessel approved'], ['allocationApproved', 'Finance go-ahead given'],
  ['lcSubmitted', 'First LC draft submitted'], ['lcPackApproved', 'First LC draft approved'], ['lcSent', 'First LC given to the bank'], ['lcIssued', 'First LC issued'],
];

function StageDates() {
  const { t } = useWork();
  const q = useMis({ trade: t.id });
  const rows = q.data?.rows.filter((r) => r.tradeId === t.id) ?? [];
  const first = (k: DateKey) => rows.map((r) => r.dates[k]).find((d) => !!d) ?? (k === 'tcReceived' ? t.receivedAt ?? t.received : null);
  return (
    <Card>
      <CardHeader level={3} title="Stage dates" meta="From the audit trail" />
      {q.isPending ? <CardBody className="space-y-2"><Skeleton className="h-5 w-full" /><Skeleton className="h-5 w-3/4" /></CardBody> : (
        <dl className="divide-y divide-line">
          {STAGE_DATES.map(([k, label]) => { const d = first(k); return (
            <div key={k} className="grid grid-cols-[minmax(0,1fr)_auto] gap-3 px-5 py-3">
              <dt className="text-sm text-ink-600">{label}</dt>
              <dd className={cn('text-base', !d && 'text-ink-500')}>{d ? when(d) : 'Not yet'}</dd>
            </div>); })}
        </dl>
      )}
    </Card>
  );
}

const DOC_NAME: Record<DocumentKind, string> = {
  trade_confirmation: 'Trade confirmation', sales_contract: 'Sales contract', vessel_nomination: 'Vessel nomination', q88: 'Q88', vessel_update: 'Vessel update',
  bank_quote: 'Funding quote', lc_plan: 'LC plan', cost_statement: 'Cost statement', insurance_policy: 'Insurance policy', other: 'Other document',
};

/** Every stored file of the trade, with a button that opens it. */
function Documents() {
  const { t } = useWork();
  return (
    <Card>
      <CardHeader level={3} title="Documents" />
      {t.documents.length === 0 ? <CardBody className="text-base text-ink-600">No document is stored for this trade yet.</CardBody> : (
        <ul className="divide-y divide-line">{t.documents.map((d) => (
          <li key={d.id} className="flex items-center gap-3 px-5 py-3">
            <div className="min-w-0 flex-1">
              <div className="text-base font-medium">{DOC_NAME[d.kind]}</div>
              <div className="break-words text-sm text-ink-500" title={d.fileName}>{d.fileName}, {when(d.receivedAt)}</div>
            </div>
            <OpenFile id={d.id} label="Open" size="sm" />
          </li>))}
        </ul>
      )}
    </Card>
  );
}

export function Timeline() {
  const { t, m } = useWork();
  return (
    <div className="space-y-6">
    <div className="grid items-start gap-6 lg:grid-cols-2">
      <div className="min-w-0 space-y-6">
        <Card>
          <CardHeader level={3} title="Steps" />
          <CardBody>
            <ol className="relative space-y-5 border-l-2 border-line pl-6">
              {([1, 2, 3, 4, 5] as StepNo[]).map((s) => {
                const st = t.status[s];
                return (
                  <li key={s} className="relative">
                    <span className={cn('absolute -left-[2.15rem] top-0 grid size-6 place-items-center rounded-full border-2 border-surface text-xs font-semibold', st === 'done' ? 'bg-ok text-white' : st === 'active' ? 'bg-brand-600 text-white' : 'bg-surface-3 text-ink-500')}>{st === 'done' ? <Icon name="check" className="size-3" /> : s}</span>
                    <div className="text-base font-medium">{STEP_NAMES[s]}</div>
                    <div className="text-sm text-ink-600">{st === 'done' ? t.doneNotes[s] : st === 'waiting' ? 'Waiting on the counterparty' : st === 'skipped' ? t.doneNotes[s] ?? 'Skipped' : st === 'active' ? 'Open now' : s > 3 ? 'Can be prepared' : 'Not yet open'}</div>
                  </li>);
              })}
            </ol>
          </CardBody>
        </Card>
        <Card>
          <CardHeader level={3} title="LC lines" meta={t.lines.length ? plural(t.lines.length, 'line') : undefined} />
          {!t.lines.length ? <CardBody className="text-base text-ink-600">No LC line of the plan is linked to this trade yet.</CardBody> : (
            <ul className="divide-y divide-line">{t.lines.map((l) => (
              <li key={l.id} className="space-y-1 px-5 py-3 text-base">
                <div className="flex flex-wrap items-baseline justify-between gap-x-3"><span className="font-medium">{bankName(m, l)}</span><LineStateText line={l} /></div>
                <div className="num text-sm text-ink-600">{l.name}, {qtyText(l.qty)}, {lineValue(l)}, LC date {l.date ? when(l.date) : 'not known yet'}</div>
                {/* A role that may not see rates gets the banks only. */}
                {l.quote?.goAhead && <div className="text-sm text-ink-600">{PARTS.flatMap(([k, n]) => { const p = l.quote?.[k]; return p ? [`${n}: ${[p.rate, p.bank].filter(Boolean).join(', ')}`] : []; }).join('. ')}. Go-ahead by {l.quote.goAhead.by}, {when(l.quote.goAhead.at)}.</div>}
              </li>))}
            </ul>)}
        </Card>
      </div>
      <div className="min-w-0 space-y-6">
        <StageDates />
        <Documents />
      </div>
    </div>
        <Card>
          <CardHeader level={3} title="Trade log" meta="Every action, with the person and the time. Edits show the old and the new value." />
          {t.log.length === 0 ? <CardBody className="text-base text-ink-600">No actions recorded yet.</CardBody> : (
            <ul>{t.log.map((a, i) => (
              <li key={i} className="grid gap-1 border-b border-line px-5 py-3 last:border-b-0 sm:grid-cols-[9rem_10rem_minmax(0,1fr)]">
                <span className="text-sm text-ink-500">{when(a.t)}</span>
                <span className="text-sm font-medium">{a.who}</span>
                <span className="min-w-0 text-base">
                  {a.what}
                  {a.field && (
                    <span className="mt-1 block text-sm text-ink-600">
                      {a.field.charAt(0).toUpperCase() + a.field.slice(1)}: old value <span className="font-medium text-ink-950">{a.from ?? 'empty'}</span>, new value <span className="font-medium text-ink-950">{a.to ?? 'empty'}</span>
                    </span>
                  )}
                </span>
              </li>))}
            </ul>
          )}
        </Card>
    </div>
  );
}
