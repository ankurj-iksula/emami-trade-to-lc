// Purpose: the trade's history: the date each lifecycle stage was passed (taken from the audit trail,
// as MIS shows them, S6-W05 and Q-S6-F17-1), the trade's documents, the approved financing values,
// and the full trade log with the old and new value of every edit (S1-W05, S5-W05, S4-A08).
// No cost estimate and no ranking of banks: the BRD gives no formula (Q-S4-A05-1).
import { useMis } from '@/api';
import { STEP_NAMES } from '@/api/domain';
import type { DocumentKind, MisRow, StepNo } from '@/api/types';
import { Card, CardBody, CardHeader } from '@/components/ui/Card';
import { Icon } from '@/components/ui/Icon';
import { Skeleton } from '@/components/ui/display';
import { OpenFile } from '@/components/ui/files';
import { cn } from '@/lib/cn';
import { fmt, when } from '@/lib/format';
import { useLookups, useWork } from './context';

type DateKey = keyof MisRow['dates'];
const STAGE_DATES: [DateKey, string][] = [
  ['tcReceived', 'Trade confirmation email received'], ['tcConfirmed', 'Trade confirmation confirmed'], ['contractConfirmed', 'Contract confirmed'],
  ['vesselApproved', 'Vessel approved'], ['allocationApproved', 'Bank allocation approved'],
  ['lcSubmitted', 'First LC draft submitted'], ['lcPackApproved', 'First LC draft approved'], ['lcSent', 'First LC sent to the bank'], ['lcIssued', 'First LC issued'],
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
  bank_quote: 'Bank quote', insurance_policy: 'Insurance policy', other: 'Other document',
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
  const { t } = useWork();
  const { bank } = useLookups();
  const f = t.financing;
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
                    <div className="text-sm text-ink-600">{st === 'done' ? t.doneNotes[s] : st === 'waiting' ? 'Waiting on the counterparty' : st === 'skipped' ? t.doneNotes[s] ?? 'Skipped' : st === 'active' ? 'Open now' : 'Not yet open'}</div>
                  </li>);
              })}
            </ol>
          </CardBody>
        </Card>
        <Card>
          <CardHeader level={3} title="Financing" meta={f?.status === 'approved' ? `Approved by ${f.approvedBy ?? 'not recorded'}, ${when(f.approvedAt)}` : undefined} />
          <CardBody className="space-y-3 text-base">
            {!f ? <p className="text-ink-600">The financing request is made when the vessel is approved.</p>
              : f.status === 'closed' ? <p className="text-ink-600">The last request is closed. A new one is made when a vessel is approved in step 3.</p>
              : f.status !== 'approved' ? <p className="text-ink-600">{f.status === 'submitted' ? 'The allocation is waiting for approval.' : 'Treasury is preparing the allocation.'} No value is approved yet.</p>
              : f.banks.map((b) => { const q = f.quotes[b]; const p = t.packs.find((x) => x.bank === b); const code = q?.fundingCode ?? p?.fundingCode; const cost = q?.confPct ?? p?.confPct; return (
                <div key={b}>
                  <span className="block font-medium">{bank(b).name}, <span className="num">{fmt(f.alloc[b] ?? 0)} MT</span></span>
                  {/* A role that may not see bank quotes gets neither value, so nothing is said about them. */}
                  {code && <span className="text-sm text-ink-600">Funding code {code}{cost != null && <>, confirmation <span className="num">{cost.toFixed(2)}%</span> per year</>}</span>}
                </div>); })}
            {(f?.status === 'closed' ? [f, ...(t.closedFinancing ?? [])] : t.closedFinancing ?? []).map((c) => (
              <p key={c.id} className="border-t border-line pt-2 text-sm text-ink-600">Earlier request closed {when(c.closedAt)}. {c.closedReason ? `${c.closedReason.replace(/\.$/, '')}.` : ''}</p>
            ))}
          </CardBody>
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
