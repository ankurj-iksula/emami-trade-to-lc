// Purpose: Step 2, sales contract. Waits for the seller's contract (email or manual upload), shows
// the stored file and every contract term read from it, lines the contract up against the TC, and
// lets the user accept (with a reason) or reject each difference before approving. A contract with
// no TC is reviewed line by line instead. No email is sent from this step.
// Scope: BRD S2-O01, S2-W02 to S2-W09, S2-D01, S2-D02, S2-F01 to S2-F05, S2-A01 to S2-A05;
// defaults Q3, Q4, Q5, Q-S2-F03-1, Q-S2-F01-1, Q-S2-M01-1, Q-P-X20-1.
import { useState } from 'react';
import { useAccess, useUpload } from '@/api';
import { CONTRACT_GROUP_ORDER, fieldLabel } from '@/api/rules/fields';
import type { CompareRow, ManualLine } from '@/api/types';
import { ActionBar } from '@/components/layout/AppShell';
import { Button, IconButton } from '@/components/ui/Button';
import { Card, CardHeader } from '@/components/ui/Card';
import { Badge, Callout, Confidence, Empty, StateText } from '@/components/ui/display';
import { FileButton } from '@/components/ui/files';
import { Input, Switch, Textarea } from '@/components/ui/form';
import { Icon } from '@/components/ui/Icon';
import { Table, TBody, Td, Th, THead, Tr } from '@/components/ui/table';
import { notify, notifyError } from '@/components/ui/toast';
import { cn } from '@/lib/cn';
import { plural } from '@/lib/format';
import { useWork } from './context';
import { BlockerStatus, CommodityCard, FieldCard, RevisionBanner, SourceDoc } from './shared';

const DECIDED = { accepted: { label: 'Accepted', tone: 'ok' }, rejected: { label: 'Rejected', tone: 'bad' } } as const;

/** One difference: both values, its nature and size, and the user's decision with a reason (Q4). */
function DifferenceCard({ r }: { r: CompareRow }) {
  const { act, readOnly, busy } = useWork();
  const [mode, setMode] = useState<'accepted' | 'rejected' | null>(null);
  const [note, setNote] = useState('');
  const [tried, setTried] = useState(false);
  const decide = async () => {
    setTried(true);
    if (!mode || !note.trim()) return;
    const ok = await act({ type: 'decideVariance', field: r.field, decision: mode, note: note.trim() }, `${r.field}: difference ${mode}`);
    if (ok) { setMode(null); setNote(''); setTried(false); }
  };
  return (
    <Card data-open={!r.decision || undefined} className={cn(!r.decision && 'ring-1 ring-warn-line')}>
      <div className="flex flex-wrap items-center gap-2 border-b border-line px-5 py-3">
        <h3 className="text-md font-semibold">{r.field}</h3>
        {r.decision ? <Badge tone={DECIDED[r.decision].tone} icon={r.decision === 'accepted' ? 'check' : 'x'}>{DECIDED[r.decision].label}</Badge>
          : <Badge tone="warn">{r.kind === 'new' ? 'Only in the contract' : 'Differs'}</Badge>}
        {r.decision && !readOnly && <Button size="sm" variant="ghost" className="ml-auto" onClick={() => act({ type: 'decideVariance', field: r.field, decision: null }, `${r.field}: decision cleared`)}>Change decision</Button>}
      </div>
      <dl className="grid divide-line max-sm:divide-y sm:grid-cols-2 sm:divide-x">
        <div className="px-5 py-3"><dt className="text-xs text-ink-500">Trade confirmation</dt><dd className={cn('mt-0.5 text-base', r.kind === 'new' && 'text-ink-500')}>{r.tc}</dd></div>
        <div className="px-5 py-3"><dt className="text-xs text-ink-500">Sales contract</dt><dd className="mt-0.5 text-base font-medium">{r.contract}</dd></div>
      </dl>
      <dl className="grid grid-cols-[3.5rem_minmax(0,1fr)] gap-x-3 gap-y-1 border-t border-line px-5 py-3 text-sm text-ink-800">
        <dt className="font-medium">Nature</dt><dd>{r.why ?? (r.kind === 'new' ? 'The contract adds a term the TC does not state.' : 'The wording or the value is different.')}</dd>
        {r.size && <><dt className="font-medium">Size</dt><dd>{r.size}</dd></>}
        {r.decision && <><dt className="font-medium">Reason</dt><dd>{r.note ?? 'Not recorded'}</dd></>}
      </dl>
      {!r.decision && !readOnly && (mode ? (
        <div className="space-y-2 border-t border-line px-5 py-3">
          <label className="block text-sm font-medium text-ink-800" htmlFor={`why-${r.field}`}>{mode === 'accepted' ? 'Why is this difference acceptable?' : 'Why do you reject it?'}</label>
          <Textarea id={`why-${r.field}`} autoFocus rows={2} invalid={tried && !note.trim()} value={note} onChange={(e) => setNote(e.target.value)} />
          {tried && !note.trim() && <p className="text-sm text-bad">Please give a reason. It is saved in the trade log.</p>}
          {mode === 'rejected' && <p className="text-sm text-ink-600">No email is sent. Ask the seller for a revised contract outside the system. When it arrives, accept it on this step.</p>}
          <div className="flex justify-end gap-2"><Button size="sm" variant="ghost" onClick={() => { setMode(null); setTried(false); }}>Cancel</Button><Button size="sm" variant={mode === 'rejected' ? 'danger' : 'secondary'} busy={busy} onClick={() => void decide()}>{mode === 'accepted' ? 'Accept the difference' : 'Reject the difference'}</Button></div>
        </div>
      ) : (
        <div className="flex flex-wrap gap-2 border-t border-line px-5 py-3">
          <Button size="sm" variant="danger" onClick={() => setMode('rejected')}>Reject</Button>
          <Button size="sm" onClick={() => setMode('accepted')}><Icon name="check" className="text-ok" />Accept with a reason</Button>
        </div>
      ))}
    </Card>
  );
}

function CompareTable({ rows }: { rows: CompareRow[] }) {
  const [diff, setDiff] = useState(false);
  const list = diff ? rows.filter((r) => r.kind === 'var' || r.kind === 'new') : rows;
  return (
    <Card>
      <CardHeader level={3} title="TC and contract side by side" meta="Quantity, price, shipment period, payment terms, quality and origin" actions={<Switch checked={diff} onChange={setDiff} label="Differences only" />} />
      {list.length === 0 ? <p className="px-5 py-4 text-base text-ink-600">There are no differences.</p> : (
        <Table label="Trade confirmation against sales contract">
          <THead><Th>Term</Th><Th>Trade confirmation</Th><Th>Sales contract</Th><Th>Result</Th></THead>
          <TBody>{list.map((r) => (
            <Tr key={r.field} tone={r.decision === 'rejected' ? 'bad' : (r.kind === 'var' || r.kind === 'new') && !r.decision ? 'warn' : undefined}>
              <Td label="Term" strong>{r.field}</Td><Td label="TC">{r.tc}</Td><Td label="Contract">{r.contract}</Td>
              <Td label="Result" className="whitespace-nowrap">{r.kind === 'match' ? <StateText tone="ok">Matches</StateText> : r.decision ? <StateText tone={DECIDED[r.decision].tone}>{DECIDED[r.decision].label}</StateText> : <StateText tone="warn">To decide</StateText>}</Td>
            </Tr>))}
          </TBody>
        </Table>
      )}
    </Card>
  );
}

function LineRow({ l, i }: { l: ManualLine; i: number }) {
  const { th, act, readOnly } = useWork();
  const [edit, setEdit] = useState<string | null>(null);
  const found = !!l.value;
  const STATE = { pending: 'To review', approved: 'Approved', edited: 'Changed', rejected: 'Rejected' } as const;
  return (
    <Tr tone={l.state === 'rejected' ? 'bad' : undefined}>
      <Td label="Line" strong>{l.key}</Td>
      <Td label="Value">{edit != null ? (
        <div className="flex flex-wrap gap-2"><Input autoFocus aria-label={`New value for ${l.key}`} value={edit} onChange={(e) => setEdit(e.target.value)} className="min-w-40 flex-1" />
          <Button size="sm" variant="primary" disabled={!edit.trim()} onClick={() => act({ type: 'setLine', index: i, state: 'edited', value: edit.trim() }, `${l.key} changed`).then((ok) => ok && setEdit(null))}>Save</Button>
          <Button size="sm" variant="ghost" onClick={() => setEdit(null)}>Cancel</Button></div>
      ) : <div className="min-w-0"><span className={cn(!found && 'text-warn')}>{l.value || 'Not found in the contract'}</span>{l.manual && <Badge tone="neutral" icon="edit" className="ml-2">Entered by hand</Badge>}</div>}</Td>
      <Td label="Confidence">{found && !l.manual ? <Confidence value={l.confidence} thresholds={th} checked={l.state !== 'pending'} /> : <span className="text-sm text-ink-500">{l.manual ? 'Typed' : 'Not read'}</span>}</Td>
      <Td label="Decision">
        <div className="flex flex-wrap items-center justify-end gap-1 max-md:justify-start">
          <StateText tone={l.state === 'rejected' ? 'bad' : l.state === 'pending' ? 'warn' : 'ok'} className="mr-1 whitespace-nowrap">{STATE[l.state]}</StateText>
          {!readOnly && edit == null && <>
            <IconButton size="sm" icon="check" label={`Approve ${l.key}`} onClick={() => act({ type: 'setLine', index: i, state: 'approved' })} />
            <IconButton size="sm" icon="edit" label={`Change ${l.key}`} onClick={() => setEdit(found ? l.value : '')} />
            <IconButton size="sm" icon="x" label={`Reject ${l.key}`} onClick={() => act({ type: 'setLine', index: i, state: 'rejected' })} />
          </>}
        </div>
      </Td>
    </Tr>
  );
}

function WaitingForContract() {
  const { t, readOnly } = useWork();
  const mailbox = useAccess('mailbox');
  const up = useUpload();
  return (
    <Card>
      <Empty icon="doc" title="Waiting for the seller's contract"
        action={!readOnly && mailbox.canEdit && <FileButton variant="primary" busy={up.isPending} onFile={(f) => up.mutate([f, 'sales_contract', t.id], { onSuccess: () => notify('Contract uploaded', { description: 'The system read its terms. Check them below.' }), onError: notifyError })}>Upload contract</FileButton>}>
        The trade confirmation is confirmed. The contract appears here as soon as it reaches the trade mailbox. If it came another way, upload the file.
      </Empty>
    </Card>
  );
}

export function Step2() {
  const { t, th, act, confirm, readOnly, busy, roleNote } = useWork();
  const contractDoc = [...t.documents].reverse().find((d) => d.kind === 'sales_contract' && d.mailId !== t.pendingRevision?.mailId) ?? t.documents.find((d) => d.kind === 'sales_contract');
  if (!t.contractFields.length) return (<div className="space-y-6"><RevisionBanner kind="tc" /><RevisionBanner kind="contract" />{roleNote && t.status[2] === 'active' && <Callout tone="neutral" icon="lock">{roleNote}</Callout>}<WaitingForContract /></div>);
  const diffs = t.compare.filter((r) => r.kind === 'var' || r.kind === 'new');
  const openDiffs = diffs.filter((r) => !r.decision);
  const rejected = diffs.filter((r) => r.decision === 'rejected');
  const openLines = t.manualLines.filter((l) => l.state === 'pending');
  const unchecked = t.contractFields.filter((f) => !f.checked);
  const notFound = t.contractFields.filter((f) => !f.value).length;
  const highPending = t.manualLines.filter((l) => l.state === 'pending' && l.value && l.confidence >= th.high).length;
  const status: string[] = [];
  const rejectedLines = t.manualLines.filter((l) => l.state === 'rejected');
  const workedDates = t.contractFields.filter((f) => f.worked && !f.checked);
  // With no TC the commodity is chosen here, not in step 1.
  const commodity = t.noTc ? t.contractFields.find((f) => f.key === 'commodityMaster') : undefined;
  if (t.noTc) {
    if (commodity && !commodity.value) status.push('Choose the commodity from the commodity master.');
    if (openLines.length) status.push(`${plural(openLines.length, 'line')} still to review.`);
    if (rejectedLines.length) status.push(`You rejected ${plural(rejectedLines.length, 'line')}. Correct ${rejectedLines.length === 1 ? 'it' : 'each one'}, or ask the seller for a corrected contract outside the system.`);
  }
  else {
    if (openDiffs.length) status.push(`${plural(openDiffs.length, 'difference')} still to decide.`);
    if (rejected.length) status.push(`You rejected ${plural(rejected.length, 'difference')}. Ask the seller for a revised contract outside the system.`);
    if (unchecked.length) status.push(`${plural(unchecked.length, 'contract term')} still to check${workedDates.length ? ', with the shipment dates that were worked out from the month' : ''}.`);
  }
  if (t.pendingRevision?.kind === 'contract') status.push('A revised contract is waiting. Accept it or reject it first.');
  return (
    <>
      <div className="space-y-6">
        <RevisionBanner kind="tc" /><RevisionBanner kind="contract" />
        {contractDoc && <SourceDoc d={contractDoc} openLabel="Open contract file" />}
        {roleNote && t.status[2] === 'active' && <Callout tone="neutral" icon="lock">{roleNote}</Callout>}
        {t.noTc ? (
          <>
            <Callout tone="info" title="No trade confirmation for this contract">Review each line on its own. There is nothing to compare it with.</Callout>
            {commodity && <CommodityCard f={commodity} />}
            <Card>
              <CardHeader level={3} title="Contract read line by line" meta={`${t.manualLines.length - openLines.length} of ${t.manualLines.length} reviewed`}
                actions={!readOnly && highPending > 0 && <Button size="sm" icon="check" onClick={() => act({ type: 'approveHighConfidenceLines' }, `${highPending} lines approved`)}>Approve {highPending} high confidence lines</Button>} />
              <Table label="Contract lines"><THead><Th>Line</Th><Th>Value read</Th><Th>Confidence</Th><Th className="text-right">Decision</Th></THead>
                <TBody>{t.manualLines.map((l, i) => <LineRow key={l.key} l={l} i={i} />)}</TBody></Table>
            </Card>
          </>
        ) : (
          <>
            <p className="text-base text-ink-800">{diffs.length === 0 ? t.compare.length ? 'The contract matches the trade confirmation on every term that is compared.' : 'There is nothing to compare yet. Check each contract term below.' : openDiffs.length ? `The contract differs from the trade confirmation on ${plural(diffs.length, 'term')}. Accept each difference with a reason, or reject it.` : `The contract differs from the trade confirmation on ${plural(diffs.length, 'term')}. Each one is decided.`}</p>
            {diffs.length > 0 && <div className="space-y-4">{diffs.map((r) => <DifferenceCard key={r.field} r={r} />)}</div>}
            <CompareTable rows={t.compare} />
            <FieldCard title="Contract terms" doc="contract" fields={t.contractFields} editable={!readOnly} order={[...CONTRACT_GROUP_ORDER, 'Clause text']} />
            {notFound > 0 && <p className="text-sm text-ink-600">A term that is not found stays empty. If step 5 needs it, the LC draft asks for it. Terms not found: {t.contractFields.filter((f) => !f.value).map((f) => fieldLabel('contract', f.key)).join(', ')}.</p>}
          </>
        )}
      </div>
      {!readOnly && (
        <ActionBar tone={status.length ? 'warn' : 'ok'} status={status.length ? <BlockerStatus items={status} what="approve" /> : 'Everything is decided. Approving makes this contract the source for the vessel, financing and LC steps.'}
          more={[{ label: 'Leave unconfirmed', danger: true, onClick: () => confirm({ title: 'Leave this contract unconfirmed?', body: 'The trade stays at step 2. No email is sent. Ask the seller for a corrected contract outside the system.', confirm: 'Leave unconfirmed', reasonLabel: 'Why are you leaving it unconfirmed?', danger: true }, (reason) => act({ type: 'rejectStep', step: 2, reason }, 'Contract left unconfirmed')) }]}>
          <Button variant="primary" icon="check" busy={busy} disabled={status.length > 0} onClick={() => act({ type: 'approveStep', step: 2 }, 'Contract approved', { undo: { type: 'undoApprove', step: 2 }, description: 'Step 3 is now open.' })}>Approve contract</Button>
        </ActionBar>
      )}
    </>
  );
}
