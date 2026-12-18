// Purpose: Step 1, trade confirmation (TC). Shows the stored TC and how it was read, then every term
// the system read with its confidence. The user checks, corrects or types each term, picks between
// the email body and the PDF where they differ, and confirms. No email is sent from this step.
// Scope: BRD S1-W01 to S1-W09, S1-D01, S1-F01 to S1-F08, S1-A02 to S1-A05, S1-M01, S1-M02;
// defaults Q1, Q2, Q-S1-M02-1, Q-S1-M01-1, Q-S1-F02-1, Q-S1-F05-1, Q-P-X20-1.
import { useMails } from '@/api';
import { byRef } from '@/api/domain';
import { TC_KEYS, TC_REQUIRED, fieldLabel } from '@/api/rules/fields';
import type { TcField } from '@/api/types';
import { ActionBar } from '@/components/layout/AppShell';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Callout, Empty } from '@/components/ui/display';
import { plural, when } from '@/lib/format';
import { useWork } from './context';
import { BlockerStatus, FieldCard, MasterSelect, RevisionBanner, SourceDoc } from './shared';

const ORDER = ['Reference', 'Parties', 'Goods', 'Quantity and price', 'Shipment and payment'];
const required = (k: string) => (TC_REQUIRED as string[]).includes(k);

/** What still blocks the confirmation, in plain sentences. */
function blockers(fields: TcField[], revision: boolean) {
  const out: string[] = [];
  const missing = fields.filter((f) => required(f.key) && !f.value);
  if (missing.length) out.push(`${plural(missing.length, 'field')} not found. Type ${missing.length === 1 ? 'it' : 'them'} before you confirm: ${missing.map((f) => fieldLabel('tc', f.key)).join(', ')}.`);
  if (fields.some((f) => f.key === 'commodityMaster' && !f.value)) out.push('Choose the commodity from the commodity master.');
  const diff = fields.filter((f) => f.bodyValue != null && !f.checked);
  if (diff.length) out.push(`The email body and the PDF differ on ${diff.map((f) => fieldLabel('tc', f.key)).join(', ')}. Pick the value to use.`);
  const open = fields.filter((f) => !f.checked && f.value && f.bodyValue == null);
  if (open.length) out.push(`${plural(open.length, 'field')} still to check.`);
  if (revision) out.push('A revised TC is waiting. Accept it or reject it first.');
  return out;
}

export function Step1() {
  const { t, m, act, confirm, readOnly, busy, roleNote } = useWork();
  const mails = useMails().data ?? [];
  if (t.status[1] === 'skipped' || t.noTc) {
    return <Card><Empty icon="doc" title="No trade confirmation for this trade">The seller's contract was uploaded by hand and no TC exists. Step 2 reviews each line of the contract on its own.</Empty></Card>;
  }
  if (t.status[1] === 'waiting') {
    return <Callout tone="warn" icon="clock" title="Waiting for the trade confirmation">The step opens when the TC reaches the trade mailbox.</Callout>;
  }
  const tcDoc = t.documents.find((d) => d.kind === 'trade_confirmation');
  const copies = mails.filter((x) => x.duplicateOf && x.trade === t.id);
  const unreadable = tcDoc?.extraction === 'unreadable';
  const left = t.log.find((a) => a.what.startsWith('Left step 1 unconfirmed'));
  const list = blockers(t.tcFields, t.pendingRevision?.kind === 'tc');
  const comName = (id: string) => byRef(m.commodities, id)?.name ?? id;
  const comOptions = m.commodities.map((c) => ({ value: c.id, label: c.code ? `${c.name} (${c.code})` : c.name }));
  const editable = !readOnly;
  // A trade confirmed before the choice existed has none, and nothing can be chosen after the confirmation.
  const confirmed = t.status[1] === 'done';
  return (
    <>
      <div className="space-y-6">
        <RevisionBanner kind="tc" />
        {tcDoc ? (
          <SourceDoc d={tcDoc} openLabel="Open original TC (PDF)" extra={copies.length > 0 && (
            <p className="mt-1 text-sm text-ink-600">The same TC arrived again on {copies.map((c) => when(c.time)).join(', ')}. It was stored with this trade as a copy. No second trade was made.</p>
          )} />
        ) : <Callout tone="neutral" title="No stored TC file">The terms below were entered on this trade without a stored document.</Callout>}
        {t.status[1] === 'done' && t.confirmedBy && <Callout tone="ok" title={`Confirmed by ${t.confirmedBy}${t.confirmedAt ? ` on ${when(t.confirmedAt)}` : ''}`}>The trade is in the contract stage.</Callout>}
        {unreadable && t.status[1] !== 'done' && (
          <Callout tone="warn" title="The system could not read this TC">The scan is too poor to read. Open the original and type each term by hand. Every value you type is marked as entered by hand.</Callout>
        )}
        {tcDoc?.extraction === 'notEnglish' && <Callout tone="warn" title="This TC is not in English">Only English documents are read. Type each term by hand from the original.</Callout>}
        {left && t.status[1] === 'active' && <Callout tone="warn" title={`Left unconfirmed by ${left.who} on ${when(left.t)}`}>{left.what.replace(/^Left step 1 unconfirmed: /, 'Reason: ')}</Callout>}
        {roleNote && t.status[1] === 'active' && <Callout tone="neutral" icon="lock">{roleNote}</Callout>}
        <FieldCard title="Terms read from the TC" doc="tc" fields={t.tcFields} editable={editable} order={ORDER}
          row={(f) => ({
            required: required(f.key) || (f.key === 'commodityMaster' && !confirmed),
            ...(f.key === 'commodityMaster' ? {
              display: comName,
              choice: true,
              settled: confirmed && !f.value,
              empty: confirmed ? { text: 'No commodity was chosen for this trade' } : { text: 'Not chosen yet', hint: comOptions.length ? 'Choose the commodity from the commodity master. You cannot confirm without it.' : 'The commodity master is empty. Ask an administrator to add the commodity first (Admin, Commodities).' },
              editor: (v: string, set: (x: string) => void) => <MasterSelect label={TC_KEYS.commodityMaster} value={v} onChange={set} options={comOptions} />,
              extra: !confirmed && !f.value && f.raw ? (
                <div className="mt-2 flex flex-wrap items-center gap-2 text-sm text-ink-600">The system suggests {comName(f.raw)}. You choose.
                  {editable && <Button size="sm" onClick={() => act({ type: 'editField', key: 'commodityMaster', value: f.raw! }, 'Commodity chosen', { undo: { type: 'revertField', key: 'commodityMaster' } })}>Use the suggestion</Button>}
                </div>
              ) : undefined,
            } : {}),
          })} />
      </div>
      {!readOnly && (
        <ActionBar tone={list.length ? 'warn' : 'ok'} status={list.length ? <BlockerStatus items={list} what="confirm" /> : 'Every term is checked. Confirming moves the trade to the contract stage.'}
          more={[{ label: 'Leave this trade unconfirmed', danger: true, onClick: () => confirm({ title: 'Leave this trade unconfirmed?', body: 'The trade stays at step 1 and does not go on to the contract stage. No email is sent. If the TC is wrong, ask the broker for a corrected TC outside the system.', confirm: 'Leave unconfirmed', reasonLabel: 'Why are you leaving it unconfirmed?', danger: true }, (reason) => act({ type: 'rejectStep', step: 1, reason }, 'Trade left unconfirmed')) }]}>
          <Button variant="primary" icon="check" busy={busy} disabled={list.length > 0}
            onClick={() => act({ type: 'approveStep', step: 1 }, 'Trade confirmed', { undo: { type: 'undoApprove', step: 1 }, description: 'The trade is now in the contract stage.' })}>Confirm trade</Button>
        </ActionBar>
      )}
    </>
  );
}

