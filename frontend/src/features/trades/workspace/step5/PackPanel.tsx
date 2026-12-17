// Purpose: one bank's LC draft: the locked header values from the approved allocation, the status
// strip (Draft, Submitted for approval, Approved, Sent to bank, Issued, Q13), the next action for
// this user, and the fields, declarations and documents tabs.
// Workflow: the preparer submits; a different user with LC edit rights approves or returns it with
// a reason (Q10); only an approved pack can be emailed, after the user sees the email (Q-S5-X04-1);
// the LC number and issue date are typed after the bank issues the LC (Q12).
import { useState } from 'react';
import { useExportView, useTemplates } from '@/api';
import { LC_FLOW, missingItems, PACK_STATUS, toFill } from '@/api/rules/lc';
import type { EmailDraft, Pack } from '@/api/types';
import { Button } from '@/components/ui/Button';
import { Card, Fact } from '@/components/ui/Card';
import { Badge, Callout } from '@/components/ui/display';
import { Field, Input } from '@/components/ui/form';
import { Icon } from '@/components/ui/Icon';
import { Dialog } from '@/components/ui/overlay';
import { TabPanel, Tabs } from '@/components/ui/Tabs';
import { notifyError } from '@/components/ui/toast';
import { cn } from '@/lib/cn';
import { fmt, NR, show, usd, when } from '@/lib/format';
import { useLookups, useWork } from '../context';
import { EmailDrawer } from '../shared';
import { DeclarationsTab } from './Declarations';
import { DocumentsTab } from './Documents';
import { FieldsTab } from './Fields';
import { approvedVesselOf, exported, STATE_TONE, useFields } from './lib';

function Lifecycle({ pack }: { pack: Pack }) {
  const at = LC_FLOW.indexOf(pack.state);
  return (
    <ol className="flex flex-wrap items-center gap-2 text-sm" aria-label={`LC status: ${PACK_STATUS[pack.state]}`}>
      {LC_FLOW.map((s, i) => (
        <li key={s} className="flex items-center gap-2">
          <span className={cn('inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 font-medium', at < 0 ? 'text-ink-500' : i < at ? 'text-ok' : i === at ? 'bg-brand-50 text-brand-800 ring-1 ring-brand-200' : 'text-ink-500')}>
            {at >= 0 && i < at ? <Icon name="check" className="size-3.5" /> : <span className="num">{i + 1}</span>}{PACK_STATUS[s]}
          </span>
          {i < LC_FLOW.length - 1 && <span className="h-px w-4 bg-line-strong" aria-hidden="true" />}
        </li>))}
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
          {(id, d) => <Input id={id} aria-describedby={d} type="date" invalid={tried && onBad} value={on} onChange={(e) => setOn(e.target.value)} className="max-w-48" />}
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
    tenor: pack.tenorDays != null ? `${pack.tenorDays} days` : '', bank_contact: `${b.name} trade desk`, account: '', user: me?.name ?? t.owner,
  };
  const fill = (s: string) => s.replace(/\{([a-z_]+)\}/g, (_, k: string) => vals[k] ?? '').replace(/[ \t]{2,}/g, ' ').replace(/ ([.,])/g, '$1');
  const attachments = pack.docs.filter((d) => d.state !== 'byHand').map((d) => `${d.name}.pdf`);
  return {
    to: b.email, cc: '', attachments,
    subject: tpl ? fill(tpl.subject) : `LC application: ${t.id} - ${supplier?.name ?? ''} - USD ${fmt(pack.amount)}`,
    body: tpl ? fill(tpl.body) : `Dear Sir or Madam,\n\nPlease find attached our LC application for USD ${fmt(pack.amount)} in favour of ${supplier?.name ?? ''}, with the supporting documents.\n\nRegards,\n${me?.name ?? t.owner}\nEmami Agrotech Ltd`,
  };
}

function Actions({ pack }: { pack: Pack }) {
  const { t, act, busy, confirm, me, readOnly, roleNote } = useWork();
  const b = useLookups().bank(pack.bank);
  const [mail, setMail] = useState(false);
  const email = usePackEmail(pack);
  const exp = useExportView();
  const excel = <Button icon="excel" busy={exp.isPending} onClick={() => exp.mutate(['pack', { trade: t.id, bank: pack.bank }], { onSuccess: exported, onError: notifyError })}>Export to Excel</Button>;
  if (readOnly || roleNote) return excel;
  const mine = pack.preparedBy === me?.name;
  return (
    <>
      {excel}
      {pack.state === 'draft' && (
        <Button variant="primary" icon="send" busy={busy} onClick={() => act({ type: 'submitPack', bank: pack.bank }, `${b.short} LC draft submitted for approval`, { description: 'A different user with LC rights approves it.' })}>
          Submit for approval
        </Button>
      )}
      {pack.state === 'submitted' && !mine && (
        <>
          <Button variant="danger" icon="undo" onClick={() => confirm({ title: `Return the ${b.short} LC draft for changes?`, body: 'The draft goes back to the preparer, who changes it and submits it again.', confirm: 'Return for changes', reasonLabel: 'What must be changed?', danger: true },
            (reason) => act({ type: 'returnPack', bank: pack.bank, reason }, `${b.short} LC draft returned for changes`))}>Return for changes</Button>
          <Button variant="ok" icon="check" onClick={() => confirm({ title: `Approve the ${b.short} LC draft?`, body: `You approve the LC draft for ${usd(pack.amount)}. After approval the pack can be emailed to ${b.name}.`, confirm: 'Approve', icon: 'check' },
            () => act({ type: 'approvePack', bank: pack.bank }, `${b.short} LC draft approved`))}>Approve</Button>
        </>
      )}
      {pack.state === 'approved' && <Button variant="primary" icon="send" onClick={() => setMail(true)}>Email to {b.short}</Button>}
      {pack.state === 'sent' && <RecordLc pack={pack} bankName={b.name} />}
      <EmailDrawer open={mail} onOpenChange={setMail} title={`LC pack to ${b.name}`} sendLabel="Send pack" draft={email}
        send={(e) => act({ type: 'emailPack', bank: pack.bank, email: e }, `LC pack sent to ${b.short}`, { description: 'The email is in the trade mailbox, sent items.' })} />
    </>
  );
}

function Notices({ pack, missing }: { pack: Pack; missing: string[] }) {
  const { me, readOnly, roleNote } = useWork();
  const b = useLookups().bank(pack.bank);
  const out: React.ReactNode[] = [];
  if (roleNote) out.push(<Callout key="role" tone="info">{roleNote}</Callout>);
  if (pack.state === 'onHold') out.push(<Callout key="hold" tone="warn" title="This draft is on hold">{pack.holdReason ?? 'The allocation was reopened.'} It cannot be changed, submitted or sent. After Treasury approves the allocation again, remake the drafts.</Callout>);
  if (pack.state === 'draft' && pack.returnReason) out.push(<Callout key="ret" tone="warn" title={`Returned by ${pack.decidedBy ?? 'the approver'}: ${pack.returnReason}`}>Make the changes, then submit the draft again.{pack.decidedAt ? ` Returned on ${when(pack.decidedAt)}.` : ''}</Callout>);
  if (pack.state === 'draft' && pack.holdReason) out.push(<Callout key="quote" tone="warn" title="The approved quote had expired">{pack.holdReason}</Callout>);
  if (pack.state === 'draft' && !readOnly) {
    out.push(missing.length
      ? <Callout key="miss" tone="warn" title={`${missing.length} ${missing.length === 1 ? 'item is' : 'items are'} missing before you can submit`}>
          <ul className="mt-1 list-disc space-y-0.5 pl-5">{missing.slice(0, 8).map((x) => <li key={x}>{x}</li>)}</ul>
          {missing.length > 8 && <p className="mt-1">And {missing.length - 8} more. Use "Show only fields to fill" on the LC fields tab.</p>}
        </Callout>
      : <Callout key="ok" tone="ok" title="Everything required is filled">Check the documents, then submit the draft for approval.</Callout>);
  }
  if (pack.state === 'submitted') {
    out.push(pack.preparedBy === me?.name && !roleNote
      ? <Callout key="sub" tone="info" title="Waiting for approval">You submitted this draft on {when(pack.submittedAt)}. A different user with LC rights must approve it or return it.</Callout>
      : <Callout key="sub" tone="info" title={`Submitted for approval by ${pack.submittedBy ?? pack.preparedBy ?? NR} on ${when(pack.submittedAt)}`}>Check the fields, declarations and documents, then approve the draft or return it for changes.</Callout>);
  }
  if (pack.state === 'approved') out.push(<Callout key="app" tone="ok" title={`Approved by ${pack.decidedBy ?? NR} on ${when(pack.decidedAt)}`}>Check the email and send the pack to {b.name}. Nothing is sent until you press send.</Callout>);
  if (pack.state === 'sent') out.push(<Callout key="sent" tone="info" title={`Sent to ${b.name}`}>When the bank issues the LC, record the LC number and the issue date here.</Callout>);
  if (pack.state === 'issued') out.push(<Callout key="iss" tone="ok" title={`LC ${pack.lcNo ?? ''} issued on ${when(pack.issuedOn)}`}>The LC is in the LC register. Amendments are handled outside the system.</Callout>);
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
    <div className="space-y-5">
      <Card>
        <div className="flex flex-wrap items-start gap-4 px-5 py-4">
          <div className="min-w-0 flex-1">
            <h3 className="flex flex-wrap items-center gap-2 text-md font-semibold">{b.name}<Badge tone={STATE_TONE[pack.state]}>{PACK_STATUS[pack.state]}</Badge></h3>
            <p className="text-sm text-ink-600">Prepared by {pack.preparedBy ?? NR}. Values from the allocation approved in step 4 are locked.</p>
          </div>
          <div className="flex flex-wrap items-center gap-2"><Actions pack={pack} /></div>
        </div>
        <div className="grid grid-cols-2 gap-2 border-t border-line px-5 py-4 sm:grid-cols-3 xl:grid-cols-4">
          <Fact label="Quantity"><span className="num">{fmt(pack.qty)} MT</span></Fact>
          <Fact label="LC amount"><span className="num">{usd(pack.amount)}</span></Fact>
          <Fact label="Funding code">{show(pack.fundingCode)}</Fact>
          <Fact label="Confirmation cost">{show(pack.confPct, (x) => `${x.toFixed(2)}% per year`)}</Fact>
          <Fact label="Tenor">{show(pack.tenorDays, (x) => `${x} days`)}</Fact>
          <Fact label="Vessel">{vessel ? `${vessel.name}${vessel.imo ? `, IMO ${vessel.imo}` : ''}` : NR}</Fact>
          <Fact label="Status">{PACK_STATUS[pack.state]}</Fact>
          <Fact label="Preparer">{show(pack.preparedBy)}</Fact>
          <div className="col-span-2 sm:col-span-3 xl:col-span-4"><Fact label="Amount in words">{pack.amountWords}</Fact></div>
        </div>
        <div className="border-t border-line px-5 py-3"><Lifecycle pack={pack} /></div>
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
