// Purpose: Step 3, vessel and compliance. Lists every nomination (a substitute is a new one), shows the
// trade, the nominated vessel's details read from the nomination and its Q88 for review, the contract
// link, the checklist (IMO number, capacity, insurance, class, plus the age and demurrage settings)
// and the vessel timeline. Approving needs a reason for each flagged or check-by-hand line. No email
// is sent from this step: a vessel that is not accepted is replaced by the seller outside the system.
// Scope: BRD S3-O01, S3-W01 to S3-W09, S3-D01, S3-D02, S3-F01 to S3-F09, S3-A01 to S3-A07;
// defaults Q6, Q7, Q8, Q-S3-A02-1, Q-S3-A04-1, Q-S3-A05-1, Q-S3-A06-2, Q-S3-A07-1, Q-S3-F03-1, Q-S3-F04-1, Q-S3-M01-1.
import { useState } from 'react';
import { useAccess, useUpload } from '@/api';
import type { CheckResult, Nomination, VesselEvent } from '@/api/types';
import { ActionBar } from '@/components/layout/AppShell';
import { Button, LinkButton } from '@/components/ui/Button';
import { Card, CardBody, CardHeader, Fact } from '@/components/ui/Card';
import { Badge, Callout, Empty, StateText } from '@/components/ui/display';
import { FileButton, OpenFile } from '@/components/ui/files';
import { Textarea } from '@/components/ui/form';
import { Table, TBody, Td, Th, THead, Tr } from '@/components/ui/table';
import { notify, notifyError } from '@/components/ui/toast';
import { fmt, plural, when } from '@/lib/format';
import { useLookups, useWork } from './context';
import { FieldCard, RevisionBanner } from './shared';

const RESULT = { pass: { tone: 'ok', label: 'Meets the check' }, flag: { tone: 'bad', label: 'Flagged' }, hand: { tone: 'warn', label: 'Check by hand' } } as const;
const NOM_STATE: Record<Nomination['status'], { tone: 'ok' | 'warn' | 'bad' | 'neutral'; label: string }> = {
  pending: { tone: 'warn', label: 'Under review' }, approved: { tone: 'ok', label: 'Approved' }, notAccepted: { tone: 'bad', label: 'Not accepted' }, substituted: { tone: 'neutral', label: 'Replaced by a later nomination' },
};
const EVENT: Record<VesselEvent['kind'], string> = { nomination: 'Nomination', eta: 'ETA update', etd: 'ETD update', loading: 'Loading', discharge: 'Discharge', portChange: 'Port change', other: 'Vessel update' };
const sameName = (a: string, b: string) => a.toLowerCase().replace(/[^a-z]/g, '').startsWith(b.toLowerCase().replace(/[^a-z]/g, '').slice(0, 5));

/** The nomination under review: the latest that is pending or approved. */
const currentOf = (list: Nomination[]) => [...list].reverse().find((n) => n.status === 'pending' || n.status === 'approved');

function Nominations({ list, current }: { list: Nomination[]; current?: Nomination }) {
  return (
    <Card>
      <CardHeader level={3} title="Nominations" meta={`${plural(list.length, 'nomination')}. A substitute vessel is a new nomination; the earlier one is kept.`} />
      <Table label="Vessel nominations">
        <THead><Th>Vessel</Th><Th>Received</Th><Th>Q88</Th><Th>Status</Th></THead>
        <TBody>{list.map((n) => (
          <Tr key={n.id} tone={n.id === current?.id ? 'selected' : undefined}>
            <Td label="Vessel" strong>{n.vesselName || 'Vessel name not found'}{n.imo && <span className="block text-sm font-normal text-ink-500">IMO {n.imo}</span>}</Td>
            <Td label="Received">{when(n.receivedAt)}</Td>
            <Td label="Q88">{n.q88Doc ? 'Received' : <span className="text-warn">Not received</span>}</Td>
            <Td label="Status"><StateText tone={NOM_STATE[n.status].tone}>{NOM_STATE[n.status].label}</StateText>
              {n.decidedBy && <span className="block text-sm text-ink-600">{n.decidedBy}{n.decidedAt && `, ${when(n.decidedAt)}`}</span>}
              {n.reason && <span className="block text-sm text-ink-600">Reason: {n.reason}</span>}</Td>
          </Tr>))}
        </TBody>
      </Table>
    </Card>
  );
}

/** The trade terms the vessel is checked against (S3-A03), and the contract link (S3-F09). */
function TradeCard({ n }: { n: Nomination }) {
  const { t, act, readOnly } = useWork();
  const { port } = useLookups();
  const portDiffers = !!n.dischargePort && !!port && !sameName(port.name, n.dischargePort);
  return (
    <Card>
      <CardHeader level={3} title="Trade" />
      <CardBody className="space-y-3">
        <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
          <Fact label="Contract number">{t.contractNo ?? 'Not recorded'}</Fact>
          <Fact label="Quantity">{fmt(t.qty)} MT, plus or minus {t.tol}%</Fact>
          <Fact label="Shipment">{t.shipment || 'Not recorded'}</Fact>
          <Fact label="Discharge port" flag={portDiffers}>{port?.name ?? 'Not recorded'}</Fact>
        </div>
        {portDiffers && <p className="text-sm text-warn">The nomination says {n.dischargePort}. The contract says {port?.name}. Check it with the seller.</p>}
        <div className="flex flex-wrap items-center gap-3 rounded-md border border-line bg-surface-2 px-3 py-2">
          <div className="min-w-0 flex-1 text-base">
            Contract reference in the nomination: <strong>{n.contractRef ?? 'Not found'}</strong>. {n.linkState === 'confirmed' ? <>Linked to contract <strong>{t.contractNo ?? t.tc}</strong>.</> : <>Proposed: <strong>{t.contractNo ?? t.tc}</strong>.</>}
          </div>
          {n.linkState === 'auto' ? (!readOnly ? <Button size="sm" variant="primary" icon="link" onClick={() => act({ type: 'confirmNominationLink', nomination: n.id }, 'Link confirmed')}>Confirm link</Button> : <Badge tone="warn">Link not confirmed</Badge>)
            : <Badge tone="ok" icon="check">Link confirmed</Badge>}
        </div>
      </CardBody>
    </Card>
  );
}

/** Both insurance covers with insurer and expiry (Q8). The check line says whether each is valid. */
function Covers({ n }: { n: Nomination }) {
  return (
    <Card>
      <CardHeader level={3} title="Insurance covers" meta="From the Q88. Checked against the vessel ETA, or today when there is no ETA." />
      <Table label="Insurance covers">
        <THead><Th>Cover</Th><Th>Insurer</Th><Th>Expiry</Th></THead>
        <TBody>{n.insurance.map((c) => (
          <Tr key={c.kind} tone={!c.insurer && !c.expiry ? 'warn' : undefined}>
            <Td label="Cover" strong>{c.kind}</Td>
            <Td label="Insurer">{c.insurer ?? <span className="text-warn">Not found</span>}</Td>
            <Td label="Expiry">{c.expiry ? when(c.expiry) : <span className="text-warn">Not found</span>}</Td>
          </Tr>))}
        </TBody>
      </Table>
    </Card>
  );
}

function CheckLine({ c, editable }: { c: CheckResult; editable: boolean }) {
  const { t, act, busy } = useWork();
  const [text, setText] = useState('');
  const [tried, setTried] = useState(false);
  const reason = t.accepted[c.id];
  const save = async () => { setTried(true); if (!text.trim()) return; if (await act({ type: 'ackCondition', rule: c.id, reason: text.trim() }, `${c.name}: reason saved`)) { setText(''); setTried(false); } };
  return (
    <li className="grid gap-2 border-b border-line px-5 py-3.5 last:border-b-0 md:grid-cols-[10rem_minmax(0,1fr)_11rem]">
      <div className="text-base font-medium">{c.name}</div>
      <div className="min-w-0">
        <div className="text-base">{c.actual}</div>
        <div className="text-sm text-ink-600">{c.note}</div>
        <div className="text-sm text-ink-500">Rule: {c.crit}</div>
        {c.result !== 'pass' && (reason ? (
          <div className="mt-2 flex flex-wrap items-center gap-2 text-sm"><span className="text-ok">Accepted with reason: {reason}</span>{editable && <LinkButton onClick={() => act({ type: 'ackCondition', rule: c.id, reason: null }, `${c.name}: reason withdrawn`)}>Withdraw</LinkButton>}</div>
        ) : editable ? (
          <div className="mt-2 space-y-1.5">
            <label className="block text-sm font-medium text-ink-800" htmlFor={`why-${c.id}`}>Reason to accept this line</label>
            <Textarea id={`why-${c.id}`} rows={2} className="min-h-16" value={text} invalid={tried && !text.trim()} onChange={(e) => setText(e.target.value)} />
            {tried && !text.trim() && <p className="text-sm text-bad">Please give a reason. It is saved in the trade log.</p>}
            <Button size="sm" busy={busy} onClick={() => void save()}>Save reason</Button>
          </div>
        ) : <div className="mt-1 text-sm text-warn">No reason given yet.</div>)}
      </div>
      <div className="md:text-right"><StateText tone={RESULT[c.result].tone}>{RESULT[c.result].label}</StateText></div>
    </li>
  );
}

function Checklist({ editable }: { editable: boolean }) {
  const { t } = useWork();
  const open = t.checks.filter((c) => c.result !== 'pass' && !t.accepted[c.id]).length;
  return (
    <Card>
      <CardHeader level={3} title="Vessel checklist" meta={open ? `${plural(open, 'line')} need a reason` : 'Every line is met or accepted with a reason'} />
      {t.checks.length === 0 ? <p className="px-5 py-6 text-base text-ink-600">Every vessel check is switched off by the admin.</p> : <ul>{t.checks.map((c) => <CheckLine key={c.id} c={c} editable={editable} />)}</ul>}
    </Card>
  );
}

function VesselTimeline() {
  const { t, act, confirm, canEdit } = useWork();
  const events = t.vesselEmails;
  const discharged = events.filter((e) => e.kind === 'discharge').reduce((a, e) => a + (e.qtyMt ?? 0), 0);
  const closed = t.log.find((a) => a.what.startsWith('Closed the voyage'));
  return (
    <Card>
      <CardHeader level={3} title="Vessel timeline" meta="Emails about this vessel, in time order"
        actions={t.voyageClosed ? <Badge tone="neutral" icon="lock">Voyage closed</Badge> : canEdit && t.status[3] === 'done' && (
          <Button size="sm" onClick={() => confirm({ title: 'Close this voyage?', body: 'Close it when the discharge is complete. Later emails about this vessel are no longer linked to this trade. The system never closes a voyage on its own.', confirm: 'Close voyage', reasonLabel: 'Why is the voyage complete?' }, (reason) => act({ type: 'closeVoyage', reason }, 'Voyage closed'))}>Close voyage</Button>
        )} />
      <CardBody>
        {events.length === 0 ? <p className="text-base text-ink-600">No vessel emails yet. The nomination and every update appear here when they reach the trade mailbox.</p> : (
          <ol className="relative space-y-4 border-l border-line pl-5">{events.map((e) => (
            <li key={e.id} className="relative">
              <span className="absolute -left-[1.6rem] top-1.5 size-2.5 rounded-full border-2 border-surface bg-brand-500" aria-hidden="true" />
              <div className="text-xs text-ink-500">{when(e.t)}, {EVENT[e.kind]}</div>
              <div className="text-base">{e.what}</div>
              {e.qtyMt != null && <div className="text-sm font-medium">{fmt(e.qtyMt)} MT discharged</div>}
              {e.kind === 'portChange' && (e.accepted ? <div className="text-sm text-ok">Accepted. The discharge port on the vessel record is now {e.port}.</div> : (
                <div className="mt-1 flex flex-wrap items-center gap-2 text-sm"><span className="text-warn">Not accepted yet. The vessel record keeps the earlier port until you accept.</span>
                  {canEdit && !t.voyageClosed && <Button size="sm" onClick={() => confirm({ title: `Accept the change to ${e.port}?`, body: 'The discharge port on the vessel record changes. The earlier port is kept in the trade log.', confirm: 'Accept the change' }, () => act({ type: 'acceptPortChange', event: e.id }, 'Port change accepted'))}>Accept the change</Button>}</div>
              ))}
              <div className="text-sm text-ink-500">{e.from}</div>
            </li>))}
          </ol>
        )}
        <div className="mt-4 border-t border-line pt-3 text-base">Discharged so far: <strong>{fmt(Math.round(discharged * 1000) / 1000)} MT</strong> of {fmt(t.qty)} MT.</div>
        {closed && <p className="mt-1 text-sm text-ink-600">Closed by {closed.who}, {when(closed.t)}. {closed.what.replace(/^Closed the voyage: /, 'Reason: ')}</p>}
      </CardBody>
    </Card>
  );
}

function NoQ88({ n, onHand }: { n: Nomination; onHand: () => void }) {
  const { t, readOnly } = useWork();
  const mailbox = useAccess('mailbox');
  const up = useUpload();
  return (
    <Callout tone="warn" title="Q88 not received"
      action={!readOnly && <div className="flex flex-wrap gap-2">
        {mailbox.canEdit && <FileButton size="sm" busy={up.isPending} accept=".pdf,.docx,.doc,.png,.jpg" onFile={(f) => up.mutate([f, 'q88', t.id], { onSuccess: () => notify('Q88 uploaded', { description: 'Check the vessel details it gives.' }), onError: notifyError })}>Upload Q88</FileButton>}
        <Button size="sm" onClick={onHand}>Enter the details by hand</Button>
      </div>}>
      {n.vesselName || 'The vessel'} nominated on {when(n.receivedAt)}. Q88 not received. Vessel particulars not shown.
    </Callout>
  );
}

export function Step3() {
  const { t, act, confirm, readOnly, busy, roleNote } = useWork();
  const [byHand, setByHand] = useState(false);
  const list = t.nominations;
  if (!list.length) return <Empty icon="ship" title="No vessel nominated yet">The seller's nomination and the Q88 appear here as soon as they reach the trade mailbox.</Empty>;
  const n = currentOf(list);
  const showDetails = !!n && (!!n.q88Doc || byHand || n.fields.some((f) => f.manual));
  const editable = !readOnly && n?.status === 'pending';
  const open = n ? n.fields.filter((f) => !f.checked).length : 0;
  const noReason = t.checks.filter((c) => c.result !== 'pass' && !t.accepted[c.id]);
  const status: string[] = [];
  if (n) {
    if (!showDetails) status.push('The Q88 has not arrived. Upload it or enter the vessel details by hand.');
    else if (open) status.push(`${plural(open, 'vessel detail')} still to check.`);
    if (n.linkState !== 'confirmed') status.push('Confirm the link to the contract.');
    if (showDetails && noReason.length) status.push(`Give a reason for ${plural(noReason.length, 'checklist line')}: ${noReason.map((c) => c.name).join(', ')}.`);
  }
  return (
    <>
      <RevisionBanner kind="tc" /><RevisionBanner kind="contract" />
      <div className="space-y-5">
        {roleNote && t.status[3] === 'active' && <Callout tone="info">{roleNote}</Callout>}
        {(list.length > 1 || !n) && <Nominations list={list} current={n} />}
        {!n ? (
          <Callout tone="warn" title="No vessel is under review">The last vessel was not accepted. Ask the seller for a substitute outside the system. The substitute appears here as a new nomination.</Callout>
        ) : (
          <>
            <div className="flex flex-wrap items-center gap-3">
              <h3 className="text-lg font-semibold">{n.vesselName || 'Vessel name not found'}</h3>
              <StateText tone={NOM_STATE[n.status].tone}>{NOM_STATE[n.status].label}</StateText>
              <span className="text-sm text-ink-600">Nominated {when(n.receivedAt)}</span>
              {n.q88Doc && <span className="ml-auto"><OpenFile id={n.q88Doc} label="Open Q88" size="sm" /></span>}
            </div>
            {n.status === 'approved' && n.decidedBy && <Callout tone="ok" title={`Approved by ${n.decidedBy}${n.decidedAt ? ` at ${when(n.decidedAt)}` : ''}`}>The financing request for this contract and vessel was created.</Callout>}
            <TradeCard n={n} />
            {n.emailImo && <Callout tone="warn" title="The IMO number in the email is not the one in the Q88">Nomination email: {n.emailImo}. Q88: {n.imo}. The check used the Q88 value. If the email is right, correct the IMO number in the vessel details below.</Callout>}
            {!showDetails && <NoQ88 n={n} onHand={() => setByHand(true)} />}
            {showDetails && (
              <>
                <FieldCard title="Vessel details from the Q88 and the nomination" doc="q88" fields={n.fields} editable={editable} />
                <Covers n={n} />
                <Checklist editable={editable} />
              </>
            )}
          </>
        )}
        <VesselTimeline />
      </div>
      {!readOnly && n?.status === 'pending' && (
        <ActionBar tone={status.length ? 'warn' : 'ok'} status={status.length ? status.join(' ') : 'Every line is met or accepted with a reason. Approving creates the financing request.'}>
          <Button variant="danger" icon="ship" onClick={() => confirm({ title: `Mark ${n.vesselName || 'this vessel'} as not accepted?`, body: 'No email is sent. Ask the seller for a substitute outside the system. The substitute appears here as a new nomination.', confirm: 'Mark as not accepted', reasonLabel: 'Why is the vessel not accepted?', danger: true }, (reason) => act({ type: 'rejectVessel', nomination: n.id, reason }, 'Vessel marked as not accepted'))}>Mark vessel as not accepted</Button>
          <Button variant="primary" icon="check" busy={busy} disabled={status.length > 0} onClick={() => act({ type: 'approveStep', step: 3 }, `${n.vesselName || 'Vessel'} approved`, { undo: { type: 'undoApprove', step: 3 }, description: 'The financing request is created. Step 4 is now open.' })}>Approve vessel</Button>
        </ActionBar>
      )}
    </>
  );
}
