// Purpose: mailbox connection and the confidence thresholds that colour extracted values.
// Inputs: mailbox settings. Output: a manual sync, and saved thresholds (audit logged, undoable).
// Errors: thresholds must be whole numbers from 50 to 100 with medium below high.
import { useState } from 'react';
import { useAccess, useMailbox, useSaveThresholds, useSyncMailbox } from '@/api';
import type { MailboxSettings, Thresholds } from '@/api/types';
import { Button } from '@/components/ui/Button';
import { Card, CardBody, CardFooter, CardHeader, Fact } from '@/components/ui/Card';
import { ErrorState, PageSkeleton, StateText } from '@/components/ui/display';
import { Field, Input } from '@/components/ui/form';
import { notify, notifyError } from '@/components/ui/toast';
import { when } from '@/lib/format';
import { AdminGate, AdminHeader } from './shared';

function thresholdError(t: Thresholds) {
  for (const v of [t.high, t.medium]) if (!Number.isInteger(v) || v < 50 || v > 100) return 'Use whole numbers from 50 to 100.';
  if (t.medium >= t.high) return 'The medium threshold must be lower than the high threshold.';
  return undefined;
}

function Bands({ t }: { t: Thresholds }) {
  const ok = !thresholdError(t);
  const lo = ok ? t.medium : 80, hi = ok ? t.high : 90;
  return (
    <div aria-hidden="true">
      <div className="flex h-3 overflow-hidden rounded-full">
        <div className="bg-bad/80" style={{ width: `${lo}%` }} />
        <div className="bg-warn-dot/80" style={{ width: `${hi - lo}%` }} />
        <div className="bg-ok/80" style={{ width: `${100 - hi}%` }} />
      </div>
      <div className="num relative mt-1 h-4 text-xs text-ink-500">
        <span className="absolute left-0">0</span>
        <span className="absolute -translate-x-1/2" style={{ left: `${lo}%` }}>{lo}</span>
        <span className="absolute -translate-x-1/2" style={{ left: `${hi}%` }}>{hi}</span>
        <span className="absolute right-0">100</span>
      </div>
    </div>
  );
}

function ThresholdsCard({ s }: { s: MailboxSettings }) {
  const { canEdit } = useAccess('admin');
  const [t, setT] = useState(s.thresholds);
  const save = useSaveThresholds();
  const err = thresholdError(t);
  const dirty = t.high !== s.thresholds.high || t.medium !== s.thresholds.medium;
  const num = (v: string) => (v === '' ? NaN : Number(v));
  const submit = () => save.mutate([t], {
    onSuccess: () => notify('Thresholds saved', { description: 'Open trades use the new thresholds for the colours and for what still needs a check.', undo: () => save.mutate([s.thresholds], { onError: notifyError }) }),
    onError: notifyError,
  });
  return (
    <Card>
      <CardHeader title="Confidence thresholds" meta="How sure the reader must be before a value is shown as high confidence" />
      <CardBody className="space-y-5">
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="High confidence from (%)" error={err && dirty ? err : undefined} hint="At or above this, the value is green and counts as checked without a tick.">
            {(id, d) => <Input id={id} aria-describedby={d} type="number" inputMode="numeric" className="num" value={Number.isNaN(t.high) ? '' : String(t.high)} invalid={!!err && dirty} readOnly={!canEdit} onChange={(e) => setT({ ...t, high: num(e.target.value) })} />}
          </Field>
          <Field label="Medium confidence from (%)" hint="Between the two, the value is amber and should be read against the document.">
            {(id, d) => <Input id={id} aria-describedby={d} type="number" inputMode="numeric" className="num" value={Number.isNaN(t.medium) ? '' : String(t.medium)} invalid={!!err && dirty} readOnly={!canEdit} onChange={(e) => setT({ ...t, medium: num(e.target.value) })} />}
          </Field>
        </div>
        <Bands t={t} />
        <ul className="grid gap-2 text-base sm:grid-cols-3">
          <li><StateText tone="bad">Low</StateText><span className="block text-sm text-ink-600">Below {err ? 'medium' : t.medium}%. Check it against the document. It often needs a correction.</span></li>
          <li><StateText tone="warn">Medium</StateText><span className="block text-sm text-ink-600">Read against the document before ticking.</span></li>
          <li><StateText tone="ok">High</StateText><span className="block text-sm text-ink-600">{err ? 'High' : t.high}% and above. Counts as checked. A user can still correct it.</span></li>
        </ul>
      </CardBody>
      <CardFooter>
        <span className="text-sm text-ink-500">{dirty ? 'Unsaved changes' : `Saved: high ${s.thresholds.high}%, medium ${s.thresholds.medium}%`}</span>
        {canEdit && (
          <div className="ml-auto flex gap-2">
            <Button disabled={!dirty} onClick={() => setT(s.thresholds)}>Discard</Button>
            <Button variant="primary" icon="save" disabled={!dirty || !!err} busy={save.isPending} onClick={submit}>Save thresholds</Button>
          </div>
        )}
      </CardFooter>
    </Card>
  );
}

export default function MailboxSettingsPage() {
  return <AdminGate title="Mailbox and reading"><MailboxSettingsPageBody /></AdminGate>;
}

function MailboxSettingsPageBody() {
  const { data, isPending, error, refetch } = useMailbox();
  const { canEdit } = useAccess('admin');
  const sync = useSyncMailbox();
  if (isPending) return <PageSkeleton />;
  if (error) return <ErrorState error={error} onRetry={() => refetch()} />;
  return (
    <>
      <AdminHeader title="Mailbox and reading" description="The shared mailbox the system reads, and how confident the reader must be before a value is shown as ready." />
      <div className="grid items-start gap-6 xl:grid-cols-[2fr_3fr]">
        <Card>
          <CardHeader title="Mailbox" actions={canEdit &&
            <Button size="sm" icon="refresh" busy={sync.isPending} onClick={() => sync.mutate([], { onSuccess: (m) => notify('Mailbox synced', m.lastSync ? { description: `Last sync ${when(m.lastSync)}.` } : undefined), onError: notifyError })}>Sync now</Button>} />
          <CardBody className="space-y-3">
            <div className="flex flex-wrap items-center gap-3">
              <span className="min-w-0 break-all text-md font-medium max-sm:text-base">{data.address || 'No mailbox connected'}</span>
              {data.address && <StateText tone={data.connected ? 'ok' : 'bad'}>{data.connected ? 'Connected' : 'Not connected'}</StateText>}
            </div>
            <div className="grid grid-cols-2 gap-x-6 gap-y-4">
              <Fact label="Last sync">{data.lastSync ? when(data.lastSync) : 'Not checked yet'}</Fact>
              <Fact label="Emails read this week"><span className="num">{data.emailsThisWeek}</span></Fact>
            </div>
            <p className="text-sm text-ink-600">The system reads this mailbox through Microsoft 365 on a schedule. Sync now reads it at once. The connection itself is set up on the server, not on this page.</p>
          </CardBody>
        </Card>
        <ThresholdsCard key={`${data.thresholds.high}-${data.thresholds.medium}`} s={data} />
      </div>
    </>
  );
}
