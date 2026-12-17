// Purpose: the trade's history: the date each lifecycle stage was passed (taken from the audit trail,
// as MIS shows them, S6-W05 and Q-S6-F17-1), the commercial terms, the approved financing values,
// and the full trade log with the old and new value of every edit (S1-W05, S5-W05, S4-A08).
// No cost estimate and no ranking of banks: the BRD gives no formula (Q-S4-A05-1).
import { useMis } from '@/api';
import { STEP_NAMES, tradeValue } from '@/api/domain';
import type { MisRow, StepNo } from '@/api/types';
import { Card, CardBody, CardHeader } from '@/components/ui/Card';
import { Icon } from '@/components/ui/Icon';
import { Skeleton } from '@/components/ui/display';
import { cn } from '@/lib/cn';
import { fmt, usd, when } from '@/lib/format';
import { useLookups, useWork } from './context';

type DateKey = keyof MisRow['dates'];
const STAGE_DATES: [DateKey, string][] = [
  ['tcReceived', 'Trade confirmation email received'], ['tcConfirmed', 'Trade confirmation confirmed'], ['contractConfirmed', 'Contract confirmed'],
  ['vesselApproved', 'Vessel approved'], ['allocationApproved', 'Bank allocation approved'], ['lcPackApproved', 'First LC draft approved'], ['lcIssued', 'First LC issued'],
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
            <div key={k} className="grid grid-cols-[minmax(0,1fr)_auto] gap-3 px-5 py-2.5">
              <dt className="text-sm text-ink-600">{label}</dt>
              <dd className={cn('text-base', !d && 'text-ink-500')}>{d ? when(d) : 'Not yet'}</dd>
            </div>); })}
        </dl>
      )}
    </Card>
  );
}

export function Timeline() {
  const { t } = useWork();
  const { supplier, commodity, port, vessel, bank } = useLookups();
  const f = t.financing;
  const terms: [string, string][] = [['Supplier', supplier.name], ['Commodity', commodity.hs ? `${commodity.name}, HS ${commodity.hs}` : commodity.name], ['Quantity', `${fmt(t.qty)} MT, plus or minus ${t.tol}%`], ['Price', `USD ${fmt(t.price)} per MT, ${t.basis}`], ['Value', usd(tradeValue(t))], ['Payment', t.payment], ['Shipment', t.shipment], ['Discharge', port.name], ['Vessel', vessel ? `${vessel.name}, IMO ${vessel.imo}` : 'Not nominated yet']];
  return (
    <div className="grid gap-6 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
      <div className="min-w-0 space-y-6">
        <Card>
          <CardHeader level={3} title="Steps" />
          <CardBody>
            <ol className="relative space-y-5 border-l-2 border-line pl-6">
              {([1, 2, 3, 4, 5] as StepNo[]).map((s) => {
                const st = t.status[s];
                return (
                  <li key={s} className="relative">
                    <span className={cn('absolute -left-[2.15rem] top-0 grid size-6 place-items-center rounded-full border-2 border-surface text-xs font-semibold', st === 'done' ? 'bg-ok text-white' : st ? 'bg-brand-600 text-white' : 'bg-surface-3 text-ink-500')}>{st === 'done' ? <Icon name="check" className="size-3" /> : s}</span>
                    <div className="text-base font-medium">{STEP_NAMES[s]}</div>
                    <div className="text-sm text-ink-600">{st === 'done' ? t.doneNotes[s] : st === 'waiting' ? 'Waiting on the counterparty' : st === 'skipped' ? t.doneNotes[s] ?? 'Skipped' : st === 'active' ? 'Open now' : 'Not yet open'}</div>
                  </li>);
              })}
            </ol>
          </CardBody>
        </Card>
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
      <div className="min-w-0 space-y-6">
        <StageDates />
        <Card><CardHeader level={3} title="Commercial terms" /><dl className="divide-y divide-line">{terms.map(([k, v]) => <div key={k} className="grid grid-cols-[8rem_minmax(0,1fr)] gap-3 px-5 py-2.5"><dt className="text-sm text-ink-500">{k}</dt><dd className="text-base">{v}</dd></div>)}</dl></Card>
        <Card>
          <CardHeader level={3} title="Financing" meta={f?.status === 'approved' ? `Approved by ${f.approvedBy ?? 'not recorded'}, ${when(f.approvedAt)}` : undefined} />
          <CardBody className="space-y-2 text-base">
            {!f ? <p className="text-ink-600">The financing request is made when the vessel is approved.</p>
              : f.status !== 'approved' ? <p className="text-ink-600">{f.status === 'submitted' ? 'The allocation is waiting for approval.' : 'Treasury is preparing the allocation.'} No value is approved yet.</p>
              : f.banks.map((b) => { const q = f.quotes[b]; return (
                <div key={b} className="flex flex-wrap justify-between gap-x-3">
                  <span>{bank(b).name}, <span className="num">{fmt(f.alloc[b] ?? 0)} MT</span></span>
                  <span className="text-sm text-ink-600">Funding code {q?.fundingCode ?? 'not recorded'}{q?.confPct != null && <>, confirmation <span className="num">{q.confPct}%</span> per year</>}</span>
                </div>); })}
          </CardBody>
        </Card>
      </div>
    </div>
  );
}
