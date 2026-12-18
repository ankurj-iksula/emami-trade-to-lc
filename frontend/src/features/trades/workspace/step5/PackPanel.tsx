// Purpose: one bank's LC draft: the locked header values from the approved allocation, the status
// strip (Draft, Submitted for approval, Approved, Sent to bank, Issued, Q13), the state of the
// draft with who did what and when, and the fields, declarations and documents tabs. The draft's
// decision (submit, approve, return, email, record the LC number) sits in the step's action bar.
// Workflow: the preparer submits; a different user with LC edit rights approves or returns it with
// a reason (Q10); only an approved pack can be emailed, after the user sees the email (Q-S5-X04-1);
// the LC number and issue date are typed after the bank issues the LC (Q12).
import { useState } from 'react';
import { useExportView, useTemplates } from '@/api';
import { LC_FLOW, missingItems, PACK_STATUS, toFill } from '@/api/rules/lc';
import type { EmailDraft, Pack } from '@/api/types';
import { ActionBar, type BarAction } from '@/components/layout/AppShell';
import { Button } from '@/components/ui/Button';
import { Card, Fact } from '@/components/ui/Card';
import { Badge, Callout } from '@/components/ui/display';
import { DateInput, Field, Input } from '@/components/ui/form';
import { Icon } from '@/components/ui/Icon';
import { Dialog } from '@/components/ui/overlay';
import { TabPanel, Tabs } from '@/components/ui/Tabs';
import { notifyError } from '@/components/ui/toast';
import { cn } from '@/lib/cn';
import { fmt, NR, plural, show, usd, when } from '@/lib/format';
import { useLookups, useWork } from '../context';
import { EmailDrawer } from '../shared';
import { DeclarationsTab } from './Declarations';
import { DocumentsTab } from './Documents';
import { FieldsTab } from './Fields';
import { approvedVesselOf, exported, STATE_TONE, useFields } from './lib';

function Lifecycle({ pack }: { pack: Pack }) {
  const at = LC_FLOW.indexOf(pack.state);
  return (
    <ol className="flex flex-wrap items-center gap-x-3 gap-y-2" aria-label={`LC status: ${PACK_STATUS[pack.state]}`}>
      {LC_FLOW.map((s, i) => {
        const done = at >= 0 && i < at, cur = i === at;
        return (
          <li key={s} className="flex items-center gap-3">
            <span className="flex items-center gap-2">
              <span className={cn('grid size-6 shrink-0 place-items-center rounded-full text-xs font-semibold', done ? 'bg-ok text-white' : cur ? 'bg-brand-600 text-white' : 'bg-surface-3 text-ink-500')}>
                {done ? <Icon name="check" className="size-3.5 stroke-[2.5]" /> : <span className="num">{i + 1}</span>}
              </span>
              <span className={cn('text-sm', cur ? 'font-medium text-ink-950' : done ? 'text-ink-800' : 'text-ink-500')}>{PACK_STATUS[s]}</span>
            </span>
            {i < LC_FLOW.length - 1 && <span className="h-px w-6 bg-line-strong max-sm:hidden" aria-hidden="true" />}
          </li>
        );
      })}
    </ol>
  );
}

function RecordLc({ pack, bankName }: { pack: Pack; bankName: string }) {
  const { act, busy } = useWork();
  const [open, setOpen] = useState(false);
  const [no, setNo] = useState('');
  const [on, setOn] = useState('');
  const [tried, setTried] = useState(false);
  const noBad = !/^[A-Z0-9][A-Z0-9/.-]{3,23}$/.test(no.trim().toUpperCase());
  const onBad = !on;
  const save = async () => {
    setTried(true);
    if (noBad || onBad) return;
    if (await act({ type: 'recordLc', bank: pack.bank, lcNo: no.trim().toUpperCase(), issuedOn: on }, `LC ${no.trim().toUpperCase()} recorded`, { description: 'It shows as issued in the LC register.' })) setOpen(false);
  };
  return (<>
    <Button variant="primary" icon="file-check" onClick={() => { setOpen(true); setTried(false); }}>Record LC number</Button>
    <Dialog open={open} onOpenChange={setOpen} title="Record the LC number" description={`Type the LC number and the issue date from ${bankName}'s issue advice.`}
      footer={<><Button onClick={() => setOpen(false)}>Cancel</Button><Button variant="primary" busy={busy} onClick={save}>Save LC number</Button></>}>
      <div className="space-y-4">
        <Field label="LC number" hint="As the bank wrote it: 4 to 24 letters, digits, slashes or dashes." error={tried && noBad ? 'Enter the LC number as the bank wrote it.' : undefined}>
          {(id, d) => <Input id={id} aria-describedby={d} autoFocus invalid={tried && noBad} value={no} onChange={(e) => setNo(e.target.value)} className="font-mono uppercase" />}
        </Field>
        <Field label="Issue date" error={tried && onBad ? 'Enter the date the bank issued the LC.' : undefined}>
          {(id, d) => <DateInput id={id} aria-describedby={d} invalid={tried && onBad} value={on} onChange={setOn} className="max-w-48" />}
        </Field>
      </div>
    </Dialog>
  </>);
}

/** The LC pack email, from the "LC pack to bank" template when it exists. */
function usePackEmail(pack: Pack): EmailDraft {
  const { t, me } = useWork();
  const { supplier, commodity, bank } = useLookups();
  const tpl = useTemplates().data?.find((x) => x.id === 'pack');
  const b = bank(pack.bank);
  const vals: Record<string, string> = {
    trade: t.id, supplier: supplier?.name ?? '', commodity: commodity?.name ?? '', qty: fmt(pack.qty), amount: fmt(pack.amount),
    tenor: pack.tenorDays != null ? `${pack.tenorDays} days` : '', bank_contact: `${b.name} trade desk`, account: '', contract: t.contractNo ?? '', vessel: approvedVesselOf(t)?.name ?? '',
    bank: b.name, currency: 'USD', shipment_to: t.contractFields.find((f) => f.key === 'latestShipment' && f.found !== false)?.value?.trim() || (t.shipment.split(' to ').at(-1) ?? ''), user: me?.name ?? t.owner,
  };
  // A field the system cannot fill stays in braces, so the user sees it and types the value. Only the
  // account number, which is not held in the system, is left out: the sentence reads well without it.
  const fill = (s: string) => s.replace(/\{([^{}]+)\}/g, (all, k: string) => vals[k] || (k === 'account' ? '' : all)).replace(/[ \t]{2,}/g, ' ').replace(/ ([.,])/g, '$1');
  const attachments = pack.docs.filter((d) => d.state !== 'byHand').map((d) => `${d.name}.${d.pdfFileId || !d.wordFileId ? 'pdf' : 'docx'}`);
  return {
    to: b.email, cc: '', attachments,
    subject: tpl ? fill(tpl.subject) : `LC application: ${t.id} - ${supplier?.name ?? ''} - USD ${fmt(pack.amount)}`,
    body: tpl ? fill(tpl.body) : `Dear Sir or Madam,\n\nPlease find attached our LC application for USD ${fmt(pack.amount)} in favour of ${supplier?.name ?? ''}, with the supporting documents.\n\nRegards,\n${me?.name ?? t.owner}\nEmami Agrotech Ltd`,
  };
}

/** Merge fields still in braces: the system had no value for them. */
const unfilledIn = (e: Pick<EmailDraft, 'subject' | 'body'>) => [...new Set(`${e.subject} ${e.body}`.match(/\{[^{}]+\}/g) ?? [])];

/** The action bar of the open draft: where it stands on the left; on the right its secondary actions
 *  (Excel, return) and then its one decision (submit, approve, email or record the LC number). */
export function PackBar({ pack, done, total }: { pack: Pack; done: number; total: number }) {
  const { t, act, busy, confirm, me, readOnly, roleNote } = useWork();
  const b = useLookups().bank(pack.bank);
  const [mail, setMail] = useState(false);
  const email = usePackEmail(pack);
  const exp = useExportView();
  const canAct = !readOnly && !roleNote;
  const mine = !!pack.preparedBy && (pack.preparedBy === me?.name || pack.preparedBy === me?.id);
  const canDecide = canAct && pack.state === 'submitted' && !mine;
  const more: BarAction[] = [
    { label: 'Export to Excel', icon: 'excel', disabled: exp.isPending, onClick: () => exp.mutate(['pack', { trade: t.id, bank: pack.bank }], { onSuccess: exported, onError: notifyError }) },
    ...(canDecide ? [{ label: 'Return for changes', icon: 'undo' as const, danger: true, onClick: () => confirm({ title: `Return the ${b.short} LC draft for changes?`, body: 'The draft goes back to the preparer, who changes it and submits it again.', confirm: 'Return for changes', reasonLabel: 'What must be changed?', danger: true },
      (reason) => act({ type: 'returnPack', bank: pack.bank, reason }, `${b.short} LC draft returned for changes`)) }] : []),
  ];
  return (
    <ActionBar tone={done === total ? 'ok' : undefined} more={more}
      status={`${packStatusLine(pack, b.short, mine, canAct)} ${done} of ${plural(total, 'LC')} issued.`}>
      {canAct && pack.state === 'draft' && (
        <Button variant="primary" icon="send" busy={busy} onClick={() => act({ type: 'submitPack', bank: pack.bank }, `${b.short} LC draft submitted for approval`, { description: 'A different user with LC rights approves it.' })}>Submit for approval</Button>
      )}
      {canDecide && (
        <Button variant="primary" icon="check" onClick={() => confirm({ title: `Approve the ${b.short} LC draft?`, body: `You approve the LC draft for ${usd(pack.amount)}. After approval the pack can be emailed to ${b.name}.`, confirm: 'Approve', icon: 'check' },
          () => act({ type: 'approvePack', bank: pack.bank }, `${b.short} LC draft approved`))}>Approve</Button>
      )}
      {canAct && pack.state === 'approved' && <Button variant="primary" icon="send" onClick={() => setMail(true)}>Email to {b.short}</Button>}
      {canAct && pack.state === 'sent' && <RecordLc pack={pack} bankName={b.name} />}
      {canAct && <EmailDrawer open={mail} onOpenChange={setMail} title={`LC pack to ${b.name}`} sendLabel="Send pack" draft={email}
        send={async (e) => {
          const left = unfilledIn(e);
          if (left.length) { notifyError(new Error(`The email still has ${left.join(', ')}. Type the value in its place, then send the pack.`)); return false; }
          return act({ type: 'emailPack', bank: pack.bank, email: e }, `LC pack sent to ${b.short}`, { description: 'The email is in the trade mailbox, sent items.' });
        }} />}
    </ActionBar>
  );
}

/** One short line for the action bar: where the selected draft stands and what to do next. */
function packStatusLine(pack: Pack, bankShort: string, mine: boolean, canAct: boolean): string {
  switch (pack.state) {
    case 'draft': return canAct ? `${bankShort} draft. Fill what is missing, then submit it for approval.` : `${bankShort} draft, being prepared.`;
    case 'submitted': return !canAct ? `${bankShort} draft waits for approval.` : mine ? `${bankShort} draft waits for approval by a different user.` : `${bankShort} draft waits for your approval.`;
    case 'approved': return canAct ? `${bankShort} approved. Check the email and send the pack.` : `${bankShort} approved. The pack is not sent yet.`;
    case 'sent': return canAct ? `${bankShort} pack sent. Record the LC number when the bank issues the LC.` : `${bankShort} pack sent to the bank.`;
    case 'issued': return `${bankShort} LC issued.`;
    case 'onHold': return `${bankShort} draft on hold.`;
    default: return `${bankShort} draft cancelled.`;
  }
}

/** "Sent to {bank} by {name} on {time}", from the send details kept on the pack. */
const sentLine = (bankName: string, p: Pack) =>
  `Sent to ${bankName}${p.sentBy ? ` by ${p.sentBy}` : ''}${p.sentAt ? ` on ${when(p.sentAt)}` : ''}`;

function Notices({ pack, missing }: { pack: Pack; missing: string[] }) {
  const { me, readOnly, roleNote } = useWork();
  const b = useLookups().bank(pack.bank);
  const email = usePackEmail(pack);
  const unfilled = unfilledIn(email);
  const out: React.ReactNode[] = [];
  if (pack.state === 'onHold') out.push(<Callout key="hold" tone="warn" title="This draft is on hold">{pack.holdReason ?? 'The allocation was reopened.'} It cannot be changed, submitted or sent. After Treasury approves the allocation again, remake the drafts.</Callout>);
  if (pack.state === 'draft' && pack.returnReason) out.push(<Callout key="ret" tone="warn" title={`Returned by ${pack.decidedBy ?? 'the approver'}: ${pack.returnReason}`}>Make the changes, then submit the draft again.{pack.decidedAt ? ` Returned on ${when(pack.decidedAt)}.` : ''}</Callout>);
  if (pack.state === 'draft' && pack.holdReason) out.push(<Callout key="quote" tone="warn" title="The approved quote had expired">{pack.holdReason}</Callout>);
  if (pack.state === 'draft' && !readOnly && !roleNote) {
    out.push(missing.length
      ? <Callout key="miss" tone="warn" title={`${missing.length} ${missing.length === 1 ? 'item is' : 'items are'} missing before you can submit`}>
          <ul className="mt-1 list-disc space-y-1 pl-5">{missing.slice(0, 8).map((x) => <li key={x}>{x}</li>)}</ul>
          {missing.length > 8 && <p className="mt-1">And {missing.length - 8} more. Use "Show only fields to fill" on the LC fields tab.</p>}
        </Callout>
      : <Callout key="ok" tone="ok" title="Everything required is filled">Check the documents, then submit the draft for approval.</Callout>);
  }
  if (pack.state === 'submitted') {
    out.push((pack.preparedBy === me?.name || pack.preparedBy === me?.id) && !roleNote
      ? <Callout key="sub" tone="info" title="Waiting for approval">You submitted this draft on {when(pack.submittedAt)}. A different user with LC rights must approve it or return it.</Callout>
      : <Callout key="sub" tone="info" title={`Submitted for approval by ${pack.submittedBy ?? pack.preparedBy ?? NR} on ${when(pack.submittedAt)}`}>{roleNote ? 'A user with LC rights approves it or returns it for changes.' : 'Check the fields, declarations and documents, then approve the draft or return it for changes.'}</Callout>);
  }
  if (pack.state === 'approved' && !roleNote && unfilled.length) out.push(<Callout key="tokens" tone="warn" title="The email has fields the system could not fill">{unfilled.join(', ')}. Type these values in the email before you send it.</Callout>);
  if (pack.state === 'approved') out.push(<Callout key="app" tone="info" title={`Approved by ${pack.decidedBy ?? NR} on ${when(pack.decidedAt)}`}>{roleNote ? `The pack is not sent to ${b.name} yet.` : `Check the email and send the pack to ${b.name}. Nothing is sent until you press send.`}</Callout>);
  if (pack.state === 'sent') out.push(<Callout key="sent" tone="info" title={sentLine(b.name, pack)}>When the bank issues the LC, the LC number and the issue date are recorded here.</Callout>);
  if (pack.state === 'issued') out.push(<Callout key="iss" tone="ok" title={`LC ${pack.lcNo ?? ''} issued on ${when(pack.issuedOn)}`}>{pack.sentAt ? `${sentLine(b.name, pack)}. ` : ''}The LC is in the LC register. Amendments are handled outside the system.</Callout>);
  return out.length ? <div className="space-y-3">{out}</div> : null;
}

export function PackPanel({ pack }: { pack: Pack }) {
  const { t, readOnly, roleNote } = useWork();
  const b = useLookups().bank(pack.bank);
  const fields = useFields(pack);
  const [tab, setTab] = useState('fields');
  const local = missingItems(pack, fields);
  // Live mode sends the server's own reasons; they are what submit checks.
  const missing = pack.state === 'draft' && pack.problems ? pack.problems : local;
  const editable = !readOnly && !roleNote && pack.state === 'draft';
  const vessel = approvedVesselOf(t);
  const declMissing = ['FEMA declaration', 'OGL status', 'Insurance value', 'Insurance policy copy'].filter((x) => local.includes(x)).length;
  const docsMissing = pack.docs.filter((d) => d.state === 'missing').length;

  return (
    <div className="space-y-6">
      <Card>
        <h3 className="flex flex-wrap items-center gap-2 border-b border-line px-5 py-3.5 text-md font-semibold">{b.name}<Badge tone={STATE_TONE[pack.state]}>{PACK_STATUS[pack.state]}</Badge></h3>
        <div className="grid grid-cols-2 gap-x-6 gap-y-4 px-5 py-4 md:grid-cols-4">
          <Fact label="Quantity"><span className="num">{fmt(pack.qty)} MT</span></Fact>
          <Fact label="LC amount"><span className="num">{usd(pack.amount)}</span></Fact>
          <Fact label="Tenor">{show(pack.tenorDays, (x) => `${x} days`)}</Fact>
          <Fact label="Confirmation cost">{show(pack.confPct, (x) => `${x.toFixed(2)}% per year`)}</Fact>
          <Fact label="Funding code">{show(pack.fundingCode)}</Fact>
          <Fact label="Vessel">{vessel ? `${vessel.name}${vessel.imo ? `, IMO ${vessel.imo}` : ''}` : NR}</Fact>
          <Fact label="Prepared by">{show(pack.preparedBy)}</Fact>
          <Fact label="Documents generated">{when(pack.generatedAt)}</Fact>
          <div className="col-span-2 md:col-span-4"><Fact label="Amount in words">{pack.amountWords}</Fact></div>
        </div>
        <div className="border-t border-line px-5 py-3"><Lifecycle pack={pack} /></div>
        <p className="border-t border-line bg-surface-2 px-5 py-3 text-sm text-ink-600">Quantity, amount, funding code and confirmation cost come from the allocation approved in step 4 and are locked on the draft.</p>
      </Card>
      <Notices pack={pack} missing={missing} />
      <Tabs label={`${b.short} LC draft`} value={tab} onChange={setTab} tabs={[
        { value: 'fields', label: 'LC fields (MT 700)', count: fields.filter(toFill).length || undefined },
        { value: 'decl', label: 'Declarations', count: declMissing || undefined },
        { value: 'docs', label: 'Documents', count: docsMissing || undefined },
      ]}>
        <TabPanel value="fields"><FieldsTab pack={pack} fields={fields} editable={editable} /></TabPanel>
        <TabPanel value="decl"><DeclarationsTab pack={pack} editable={editable} /></TabPanel>
        <TabPanel value="docs"><DocumentsTab pack={pack} editable={editable} /></TabPanel>
      </Tabs>
    </div>
  );
}
