// Purpose: Step 3, vessel and compliance. Lists every nomination (a substitute is a new one) and shows
// each vessel in play with its details from the nomination and the Q88, the contract link, the
// checklist (IMO number, capacity, insurance, class, discharge port, age, demurrage) and the vessel
// timeline. A contract can ship on several vessels: each has its own tab, and step 3 is approved once
// for all of them. Every detail needs a value and a check, and every flagged or check-by-hand line a
// reason. Details can be checked before the contract is approved. No email is sent from this step: a
// vessel that is not accepted is replaced by the seller outside the system.
// Scope: BRD S3-O01, S3-W01 to S3-W09, S3-D01, S3-D02, S3-F01 to S3-F09, S3-A01 to S3-A07;
// defaults Q6, Q7, Q8, Q-S3-A02-1, Q-S3-A04-1, Q-S3-A05-1, Q-S3-A06-2, Q-S3-A07-1, Q-S3-F03-1, Q-S3-F04-1, Q-S3-M01-1.
import { useState } from 'react';
import { useAccess, useUpload } from '@/api';
import { NOT_GIVEN } from '@/api/rules/fields';
import type { CheckResult, Nomination, TcField, VesselEvent, VesselReview } from '@/api/types';
import { ActionBar } from '@/components/layout/AppShell';
import { Button, IconButton } from '@/components/ui/Button';
import { Card, CardBody, CardHeader, Fact } from '@/components/ui/Card';
import { Badge, Callout, Empty, StateText } from '@/components/ui/display';
import { FileButton, OpenFile } from '@/components/ui/files';
import { Textarea } from '@/components/ui/form';
import { TabPanel, Tabs } from '@/components/ui/Tabs';
import { Table, TBody, Td, Th, THead, Tr } from '@/components/ui/table';
import { notify, notifyError } from '@/components/ui/toast';
import { fmt, mt, plural, when } from '@/lib/format';
import { useLookups, useWork } from './context';
import { BlockerStatus, FieldCard, MasterSelect, RevisionBanner } from './shared';

const RESULT = { pass: { tone: 'ok', label: 'Meets the check' }, flag: { tone: 'bad', label: 'Flagged' }, hand: { tone: 'warn', label: 'Check by hand' } } as const;
const NOM_STATE: Record<Nomination['status'], { tone: 'ok' | 'warn' | 'bad' | 'neutral'; label: string }> = {
  pending: { tone: 'warn', label: 'Under review' }, approved: { tone: 'ok', label: 'Approved' }, notAccepted: { tone: 'bad', label: 'Not accepted' }, substituted: { tone: 'neutral', label: 'Replaced by a later nomination' },
};
const EVENT: Record<VesselEvent['kind'], string> = { nomination: 'Nomination', eta: 'ETA update', etd: 'ETD update', loading: 'Loading', discharge: 'Discharge', portChange: 'Port change', other: 'Vessel update' };
const sameName = (a: string, b: string) => a.toLowerCase().replace(/[^a-z]/g, '').startsWith(b.toLowerCase().replace(/[^a-z]/g, '').slice(0, 5));

const nameOf = (n: Nomination) => n.vesselName || 'Vessel name not found';

function Nominations({ list, inPlay }: { list: Nomination[]; inPlay: string[] }) {
  const { t, act, confirm, canEdit } = useWork();
  // A vessel replaced by a later one can come back: beside that one when the contract ships on both,
  // or alone when that one was turned down.
  const canKeep = canEdit && t.status[3] !== 'done';
  const alone = inPlay.length === 0;
  const keep = (n: Nomination) => confirm(alone ? { title: `Use ${nameOf(n)} for this contract again?`, body: 'The vessel comes back under review. Check its details and the checklist, then approve it.', confirm: 'Use this vessel again' } : { title: `Does this contract also ship on ${nameOf(n)}?`, body: 'The vessel comes back next to the newer one. Both are checked, and step 3 is approved once for all vessels. In step 4 each vessel gets its own quantity and bank split.', confirm: 'Keep this vessel too' },
    () => act({ type: 'keepVessel', nomination: n.id }, alone ? `${nameOf(n)} is under review again` : `${nameOf(n)} is kept on this contract`));
  return (
    <Card>
      <CardHeader level={3} title="Nominations" meta={inPlay.length > 1 ? `This contract ships on ${inPlay.length} vessels.` : `${plural(list.length, 'nomination')}. A later nomination replaces the earlier vessel, unless the contract ships on both.`} />
      <Table label="Vessel nominations">
        <THead><Th>Vessel</Th><Th>Received</Th><Th>Q88</Th><Th>Status</Th></THead>
        <TBody>{list.map((n) => (
          <Tr key={n.id} tone={inPlay.includes(n.id) ? 'selected' : undefined}>
            <Td label="Vessel" strong>{nameOf(n)}{n.imo && <span className="block text-sm font-normal text-ink-500">IMO {n.imo}</span>}</Td>
            <Td label="Received">{when(n.receivedAt)}</Td>
            <Td label="Q88">{n.q88Doc ? 'Received' : <span className="text-warn">Not received</span>}</Td>
            <Td label="Status"><StateText tone={NOM_STATE[n.status].tone}>{NOM_STATE[n.status].label}</StateText>
              {n.decidedBy && <span className="block text-sm text-ink-600">{n.decidedBy}{n.decidedAt && `, ${when(n.decidedAt)}`}</span>}
              {n.reason && <span className="block text-sm text-ink-600">Reason: {n.reason}</span>}
              {n.status === 'substituted' && canKeep && <span className="mt-2 block"><Button size="sm" onClick={() => keep(n)}>{alone ? 'Use this vessel again' : 'The contract also ships on this vessel'}</Button></span>}</Td>
          </Tr>))}
        </TBody>
      </Table>
    </Card>
  );
}

/** The vessel under review: its state, the trade terms it is checked against (S3-A03), and the
 *  link between the nomination and the contract (S3-F09). */
function VesselCard({ n }: { n: Nomination }) {
  const { t, act, readOnly } = useWork();
  const { port } = useLookups();
  const known = !!port?.id;
  const portDiffers = !!n.dischargePort && n.dischargePort !== NOT_GIVEN && known && !sameName(port.name, n.dischargePort);
  return (
    <Card>
      <CardHeader level={3} title={nameOf(n)}
        meta={<span className="inline-flex flex-wrap items-center gap-x-3 gap-y-1"><StateText tone={NOM_STATE[n.status].tone}>{NOM_STATE[n.status].label}</StateText><span className="text-ink-600">Nominated {when(n.receivedAt)}</span></span>}
        actions={n.q88Doc && <OpenFile id={n.q88Doc} label="Open Q88" size="sm" />} />
      <CardBody className="space-y-4">
        <div className="grid grid-cols-2 gap-x-5 gap-y-3 md:grid-cols-5">
          <Fact label="Contract number">{t.contractNo ?? 'Not recorded'}</Fact>
          <Fact label="Quantity">{mt(t.qty, t.tol)}</Fact>
          <Fact label="Shipment">{t.shipment || 'Not recorded'}</Fact>
          <Fact label="Discharge port in the contract" flag={portDiffers}>{port?.name ?? 'Not recorded'}</Fact>
          <Fact label="Discharge port of the vessel">{n.portName ? [n.portName, n.portCode].filter(Boolean).join(', ') : n.dischargePort || 'Not found'}</Fact>
        </div>
        {portDiffers && <p className="text-sm text-warn">The nomination says {n.dischargePort}. The contract says {port?.name}. Check it with the seller.</p>}
      </CardBody>
      <div data-open={n.linkState === 'auto' || undefined} className="flex flex-wrap items-center gap-3 border-t border-line px-5 py-3">
        <div className="min-w-0 flex-1 text-base">
          Contract reference in the nomination: <strong className="font-medium">{n.contractRef || 'Not found'}</strong>. {n.linkState === 'confirmed' ? <>Linked to contract <strong className="font-medium">{t.contractNo ?? t.tc}</strong>.</> : <>Proposed: <strong className="font-medium">{t.contractNo ?? t.tc}</strong>.</>}
        </div>
        {n.linkState === 'auto' ? (!readOnly ? <Button size="sm" icon="link" onClick={() => act({ type: 'confirmNominationLink', nomination: n.id }, 'Link confirmed')}>Confirm link</Button> : <StateText tone="warn">Link not confirmed</StateText>)
          : <StateText tone="ok">Link confirmed</StateText>}
      </div>
    </Card>
  );
}

/** The IMO number in the nomination email is not the one in the Q88 (S3-F02): shown on the field row. */
function ImoDiffers({ n }: { n: Nomination }) {
  return (
    <div className="mt-2 text-sm text-ink-800">
      <StateText tone="warn">The IMO number in the email is not the one in the Q88</StateText>
      <p className="mt-1 text-ink-600">Nomination email: {n.emailImo}. Q88: {n.imo ?? 'not found'}. The check used the Q88 value. If the email is right, correct the IMO number.</p>
    </div>
  );
}

/** Both insurance covers with insurer and expiry (Q8). The check line says whether each is valid. */
function Covers({ n }: { n: Nomination }) {
  return (
    <Card>
      <CardHeader level={3} title="Insurance covers" meta="Checked against the vessel ETA, or today when there is no ETA." />
      <Table label="Insurance covers">
        <THead><Th>Cover</Th><Th>Insurer</Th><Th>Expiry</Th></THead>
        <TBody>{n.insurance.map((c) => (
          <Tr key={c.kind}>
            <Td label="Cover" strong>{c.kind}</Td>
            <Td label="Insurer">{c.insurer ?? <span className="text-warn">Not found</span>}</Td>
            <Td label="Expiry">{c.expiry ? when(c.expiry) : <span className="text-warn">Not found</span>}</Td>
          </Tr>))}
        </TBody>
      </Table>
    </Card>
  );
}

function CheckLine({ c, v, editable }: { c: CheckResult; v: VesselReview; editable: boolean }) {
  const { act, busy } = useWork();
  const reason = v.accepted[c.id];
  const on = { rule: c.id, nomination: v.nomination };
  const field = `why-${v.nomination}-${c.id}`;
  const [text, setText] = useState('');
  const [open, setOpen] = useState(false);
  const [tried, setTried] = useState(false);
  const close = () => { setOpen(false); setText(''); setTried(false); };
  const save = async () => { setTried(true); if (!text.trim()) return; if (await act({ type: 'ackCondition', ...on, reason: text.trim() }, `${c.name}: reason saved`)) close(); };
  const needs = c.result !== 'pass';
  return (
    <li data-open={(needs && !reason) || undefined} className="border-b border-line px-5 py-3 last:border-b-0">
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <span className="text-base font-medium text-ink-950">{c.name}</span>
        <StateText tone={RESULT[c.result].tone}>{RESULT[c.result].label}</StateText>
      </div>
      <div className="mt-1 text-base">{c.actual}</div>
      <div className="text-sm text-ink-600">{c.note}</div>
      <div className="text-sm text-ink-500">Rule: {c.crit}</div>
      {needs && (open ? (
        <div className="mt-3 space-y-2">
          <label className="block text-sm font-medium text-ink-800" htmlFor={field}>Reason to accept this line</label>
          <Textarea id={field} autoFocus rows={2} value={text} invalid={tried && !text.trim()} onChange={(e) => setText(e.target.value)} />
          {tried && !text.trim() && <p className="text-sm text-bad">Please give a reason. It is saved in the trade log.</p>}
          <div className="flex justify-end gap-2"><Button size="sm" variant="ghost" onClick={close}>Cancel</Button><Button size="sm" busy={busy} onClick={() => void save()}>Save reason</Button></div>
        </div>
      ) : reason ? (
        <div className="mt-2 flex flex-wrap items-center gap-2 text-sm">
          <span className="min-w-0 text-ok">Accepted with reason: {reason}</span>
          {editable && <>
            <IconButton size="sm" icon="edit" label={`Change the reason for ${c.name}`} onClick={() => { setText(reason); setOpen(true); }} />
            <Button size="sm" variant="ghost" onClick={() => act({ type: 'ackCondition', ...on, reason: null }, `${c.name}: reason withdrawn`)}>Withdraw</Button>
          </>}
        </div>
      ) : editable ? (
        <div className="mt-2"><Button size="sm" icon="plus" onClick={() => setOpen(true)}>Add reason</Button></div>
      ) : <div className="mt-2 text-sm text-warn">No reason given yet.</div>)}
    </li>
  );
}

const openChecks = (v: VesselReview) => v.checks.filter((c) => c.result !== 'pass' && !v.accepted[c.id]);

function Checklist({ v, editable }: { v: VesselReview; editable: boolean }) {
  const open = openChecks(v).length;
  return (
    <Card>
      <CardHeader level={3} title="Vessel checklist" meta={open ? `${plural(open, 'line')} ${open === 1 ? 'needs' : 'need'} a reason` : 'Every line is met or accepted with a reason'} />
      {v.checks.length === 0 ? <p className="px-5 py-4 text-base text-ink-600">No vessel check has run yet.</p> : <ul>{v.checks.map((c) => <CheckLine key={c.id} c={c} v={v} editable={editable} />)}</ul>}
    </Card>
  );
}

function VesselTimeline({ v, n }: { v: VesselReview; n: Nomination }) {
  const { t, act, confirm, canEdit } = useWork();
  const events = v.vesselEmails;
  const discharged = events.filter((e) => e.kind === 'discharge').reduce((a, e) => a + (e.qtyMt ?? 0), 0);
  const closed = t.log.find((a) => a.what.startsWith(`Closed the voyage of ${n.vesselName}: `));
  return (
    <Card>
      <CardHeader level={3} title="Vessel timeline" meta="Emails about this vessel, in time order"
        actions={v.voyageClosed ? <Badge tone="neutral" icon="lock">Voyage closed</Badge> : canEdit && t.status[3] === 'done' && (
          <Button size="sm" onClick={() => confirm({ title: `Close the voyage of ${nameOf(n)}?`, body: 'Close it when the discharge is complete. Later emails about this vessel are no longer linked to this trade. The system never closes a voyage on its own.', confirm: 'Close voyage', reasonLabel: 'Why is the voyage complete?' }, (reason) => act({ type: 'closeVoyage', reason, nomination: v.nomination }, 'Voyage closed'))}>Close voyage</Button>
        )} />
      <CardBody>
        {events.length === 0 ? <p className="text-base text-ink-600">No vessel emails yet. The nomination and every update appear here when they reach the trade mailbox.</p> : (
          <ol className="relative space-y-4 border-l border-line pl-5">{events.map((e) => (
            <li key={e.id} className="relative">
              <span className="absolute -left-6 top-1.5 size-2.5 rounded-full border-2 border-surface bg-brand-500" aria-hidden="true" />
              <div className="text-xs text-ink-500">{when(e.t)}, {EVENT[e.kind]}</div>
              {e.dateUnsure && <div className="text-sm text-warn">This is when the forwarded email arrived. The date of the original email could not be read. Check it in the email.</div>}
              <div className="text-base">{e.what}</div>
              {e.qtyMt != null && <div className="text-sm font-medium">{fmt(e.qtyMt)} MT discharged</div>}
              {e.kind === 'portChange' && (e.accepted ? <div className="text-sm text-ok">Accepted. The discharge port on the vessel record is now {e.port}.</div> : (
                <div className="mt-1 flex flex-wrap items-center gap-2 text-sm"><span className="text-warn">Not accepted yet. The vessel record keeps the earlier port until you accept.</span>
                  {canEdit && !v.voyageClosed && <Button size="sm" onClick={() => confirm({ title: `Accept the change to ${e.port}?`, body: 'The discharge port on the vessel record changes. The earlier port is kept in the trade log.', confirm: 'Accept the change' }, () => act({ type: 'acceptPortChange', event: e.id }, 'Port change accepted'))}>Accept the change</Button>}</div>
              ))}
              <div className="text-sm text-ink-500">{e.from}{e.forwardedBy && `. Forwarded by ${e.forwardedBy}`}</div>
            </li>))}
          </ol>
        )}
        <div className="mt-4 border-t border-line pt-3 text-base">{discharged ? <>Discharged so far: <strong className="font-medium">{fmt(Math.round(discharged * 1000) / 1000)} MT</strong> of {mt(t.qty)}.</> : 'No discharge is reported yet.'}</div>
        {closed && <p className="mt-1 text-sm text-ink-600">Closed by {closed.who}, {when(closed.t)}. Reason: {closed.what.split(': ').slice(1).join(': ')}</p>}
      </CardBody>
    </Card>
  );
}

/** What a nomination email always gives. More than these means the email carried the vessel details. */
const BASICS = ['vesselName', 'imo', 'emailImo', 'contractRef', 'dischargePort', 'eta'];

function NoQ88({ n, onHand }: { n: Nomination; onHand?: () => void }) {
  const { t, readOnly } = useWork();
  const mailbox = useAccess('mailbox');
  const up = useUpload();
  return (
    <Callout tone="warn" title="Q88 not received"
      action={!readOnly && <div className="flex flex-wrap gap-2">
        {mailbox.canEdit && <FileButton size="sm" busy={up.isPending} accept="" onFile={(f) => up.mutate([f, 'q88', t.id], { onSuccess: () => notify('Q88 uploaded', { description: 'Check the vessel details it gives.' }), onError: notifyError })}>Upload Q88</FileButton>}
        {onHand && <Button size="sm" onClick={onHand}>Enter the details by hand</Button>}
      </div>}>
      {n.vesselName || 'The vessel'} was nominated on {when(n.receivedAt)}. {onHand ? 'The vessel details appear when the Q88 arrives. You can also type them from the nomination.' : 'The details below were read from the nomination email. Check them against the Q88 when it arrives.'}
    </Callout>
  );
}

/** The discharge port of the vessel, chosen from the port master. The server suggests the record
 *  whose name the nomination gives. Later steps and reports use the chosen port. */
function usePortRow() {
  const { m } = useWork();
  const ports = m.ports.filter((p) => p.type !== 'Load');
  const name = (id: string) => { const p = m.ports.find((x) => x.id === id); return p ? [p.name, p.code].filter(Boolean).join(', ') : id; };
  return (f: TcField) => ({
    choice: true, display: name, settled: !ports.length,
    empty: ports.length ? { text: 'Not chosen yet', hint: 'Choose the port from the port master.' } : { text: 'The port master has no discharge port' },
    suggest: f.raw && ports.some((p) => p.id === f.raw) ? { value: f.raw, name: ports.find((p) => p.id === f.raw)!.name } : undefined,
    editor: (value: string, set: (v: string) => void) => <MasterSelect label="Discharge port in the master" value={value} onChange={set} options={ports.map((p) => ({ value: p.id, label: name(p.id) }))} />,
  });
}

/** Without a Q88, the details still show once the nomination email itself gave more than the vessel,
 *  the contract, the port and the ETA. */
const fromEmailOnly = (n: Nomination) => !n.q88Doc && n.fields.some((f) => f.value && !BASICS.includes(f.key));
const hasDetails = (n: Nomination) => !!n.q88Doc || fromEmailOnly(n) || n.fields.some((f) => f.manual);

/** What still stops the approval of one vessel, in full sentences. */
function blockersOf(v: VesselReview, n: Nomination, details: boolean, masterHasPorts: boolean): string[] {
  const out: string[] = [];
  const rows = n.fields.filter((f) => f.key !== 'portMaster');
  const empty = rows.filter((f) => !f.value).length;
  const open = rows.filter((f) => f.value && !f.checked).length;
  const noReason = openChecks(v);
  if (!details) out.push('The Q88 has not arrived. Upload it or enter the vessel details by hand.');
  else {
    if (empty) out.push(`${plural(empty, 'vessel detail')} ${empty === 1 ? 'is' : 'are'} empty. Type the value, or choose ${NOT_GIVEN}.`);
    if (open) out.push(`${plural(open, 'vessel detail')} still to check.`);
    if (masterHasPorts && n.fields.some((f) => f.key === 'portMaster' && !f.value)) out.push('Choose the discharge port from the port master.');
  }
  if (n.linkState !== 'confirmed') out.push('Confirm the link to the contract.');
  if (details && noReason.length) out.push(`Give a reason for ${plural(noReason.length, 'checklist line')}: ${noReason.map((c) => c.name).join(', ')}.`);
  return out;
}

/** One vessel in play: its details, covers, checklist and timeline. */
function VesselPanel({ v, n, details, onHand }: { v: VesselReview; n: Nomination; details: boolean; onHand: () => void }) {
  const { readOnly } = useWork();
  const portRow = usePortRow();
  const editable = !readOnly && n.status === 'pending';
  const imoRow = n.fields.some((f) => f.key === 'emailImo') ? 'emailImo' : 'imo';
  return (
    <div className="space-y-6">
      {n.status === 'approved' && n.decidedBy && <Callout tone="ok" title={`Approved by ${n.decidedBy}${n.decidedAt ? ` on ${when(n.decidedAt)}` : ''}`}>The financing request for this contract and vessel was created.</Callout>}
      <VesselCard n={n} />
      {!details ? <div data-open><NoQ88 n={n} onHand={onHand} /></div> : fromEmailOnly(n) && n.status === 'pending' && <NoQ88 n={n} />}
      {!details && n.emailImo && <ImoDiffers n={n} />}
      {details && (
        <>
          <FieldCard title={n.q88Doc ? 'Vessel details from the Q88 and the nomination' : 'Vessel details from the nomination'} doc="q88" fields={n.fields} editable={editable}
            row={(f) => ({ nomination: n.id, ...(f.key === 'portMaster' ? portRow(f) : {}), ...(f.key === imoRow && n.emailImo ? { extra: <ImoDiffers n={n} /> } : {}) })} />
          <Covers n={n} />
          <Checklist v={v} editable={editable} />
        </>
      )}
      <VesselTimeline v={v} n={n} />
    </div>
  );
}

export function Step3() {
  const { t, m, act, confirm, readOnly, canEdit, busy, roleNote } = useWork();
  const [byHand, setByHand] = useState<string[]>([]);
  const [tab, setTab] = useState('');
  const list = [...t.nominations].sort((a, b) => b.receivedAt.localeCompare(a.receivedAt));
  if (!list.length) return <Card><Empty icon="ship" title="No vessel nominated yet">The seller's nomination and the Q88 appear here as soon as they reach the trade mailbox.</Empty></Card>;
  const inPlay = t.vessels.flatMap((v) => { const n = t.nominations.find((x) => x.id === v.nomination); return n ? [{ v, n }] : []; });
  const several = inPlay.length > 1;
  const shown = inPlay.find((x) => x.v.nomination === tab) ?? inPlay[0];
  const details = (n: Nomination) => hasDetails(n) || byHand.includes(n.id);
  const masterHasPorts = m.ports.some((p) => p.type !== 'Load');
  const blockers = (x: { v: VesselReview; n: Nomination }) => blockersOf(x.v, x.n, details(x.n), masterHasPorts);
  const status = inPlay.flatMap((x) => blockers(x).map((b) => (several ? `${nameOf(x.n)}: ${b}` : b)));
  // The contract of step 2 is still open: details can be checked now, the vessel is approved later.
  const early = !t.status[3];
  const pending = inPlay.filter((x) => x.n.status === 'pending');
  const names = inPlay.map((x) => nameOf(x.n)).join(' and ');
  const panel = (x: { v: VesselReview; n: Nomination }) => <VesselPanel key={x.n.id} v={x.v} n={x.n} details={details(x.n)} onHand={() => setByHand((ids) => [...ids, x.n.id])} />;
  return (
    <>
      <div className="space-y-6">
        <RevisionBanner kind="tc" /><RevisionBanner kind="contract" />
        {roleNote && t.status[3] === 'active' && <Callout tone="neutral" icon="lock">{roleNote}</Callout>}
        {early && <Callout tone="info" title={`Step ${t.current} is still open`}>You can check the vessel details now. The vessel can be approved after the contract is approved.</Callout>}
        {(list.length > 1 || !shown) && <Nominations list={list} inPlay={inPlay.map((x) => x.n.id)} />}
        {!shown ? (
          <Callout tone="warn" title="No vessel is under review">The last vessel was not accepted. Ask the seller for a substitute outside the system. The substitute appears here as a new nomination.</Callout>
        ) : several ? (
          <Tabs label="Vessels on this contract" value={shown.n.id} onChange={setTab} tabs={inPlay.map((x) => { const left = x.n.status === 'pending' ? blockers(x).length : 0; return { value: x.n.id, label: nameOf(x.n), ...(left ? { count: left } : {}) }; })}>
            {inPlay.map((x) => <TabPanel key={x.n.id} value={x.n.id}>{panel(x)}</TabPanel>)}
          </Tabs>
        ) : panel(shown)}
      </div>
      {!readOnly && canEdit && !early && pending.length > 0 && (
        <ActionBar tone={status.length ? 'warn' : 'ok'} status={status.length ? <BlockerStatus items={status} what="approve" /> : `Every line is met or accepted with a reason. Approving creates ${several ? 'one financing request for each vessel' : 'the financing request'}.`}
          more={pending.map(({ n }) => ({ label: several ? `Mark ${nameOf(n)} as not accepted` : 'Mark vessel as not accepted', danger: true, onClick: () => confirm({ title: `Mark ${n.vesselName || 'this vessel'} as not accepted?`, body: 'No email is sent. Ask the seller for a substitute outside the system. The substitute appears here as a new nomination.', confirm: 'Mark as not accepted', reasonLabel: 'Why is the vessel not accepted?', danger: true }, (reason) => act({ type: 'rejectVessel', nomination: n.id, reason }, `${nameOf(n)} marked as not accepted`)) }))}>
          <Button variant="primary" icon="check" busy={busy} disabled={status.length > 0} onClick={() => act({ type: 'approveStep', step: 3 }, `${names} approved`, { undo: { type: 'undoApprove', step: 3 }, description: `${several ? 'A financing request is created for each vessel.' : 'The financing request is created.'} Step 4 is now open.` })}>{several ? `Approve ${inPlay.length} vessels` : 'Approve vessel'}</Button>
        </ActionBar>
      )}
    </>
  );
}
