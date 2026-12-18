// Purpose: the LC application of one LC line: what it is built from and what is still open there, where it stands,
// the MT 700 fields, the declarations and the documents of the bank. The decision of the application sits in the
// step's action bar.
// Workflow: make the documents; while the company setting asks for it, a second person approves them in the app;
// print, sign and give them to the bank by hand, then record the day, which locks the LC line (D36); type the LC
// number when the bank issues the LC (Q12). Treasury and Finance can send the bank an email copy; it changes no state.
import { useState } from 'react';
import { useAccess, useExportView, useTemplates } from '@/api';
import { lcFlow, PACK_STATUS, toFill } from '@/api/rules/lc';
import type { EmailDraft, Pack, PlanLine } from '@/api/types';
import { ActionBar, type BarAction } from '@/components/layout/AppShell';
import { Button } from '@/components/ui/Button';
import { Card, Fact } from '@/components/ui/Card';
import { Badge, Callout } from '@/components/ui/display';
import { DateInput, Field, Input } from '@/components/ui/form';
import { Icon } from '@/components/ui/Icon';
import { Dialog } from '@/components/ui/overlay';
import { TabPanel, Tabs } from '@/components/ui/Tabs';
import { notify, notifyError } from '@/components/ui/toast';
import { payText } from '@/features/plan/shared';
import { todayIso } from '@/lib/clock';
import { cn } from '@/lib/cn';
import { fmt, NR, plural, show, usd, when } from '@/lib/format';
import { useLookups, useWork } from '../context';
import { EmailDrawer, latestShipment } from '../shared';
import { DeclarationsTab } from './Declarations';
import { DocumentsTab } from './Documents';
import { FieldsTab } from './Fields';
import { exported, openDeclarations, packStatus, packTone } from './lib';

function Lifecycle({ pack }: { pack: Pack }) {
  const flow = lcFlow(pack.needsCheck || pack.state === 'submitted' || pack.state === 'approved');
  const at = flow.indexOf(pack.state);
  return (
    <ol className="flex flex-wrap items-center gap-x-3 gap-y-2" aria-label={`LC status: ${packStatus(pack)}`}>
      {flow.map((s, i) => {
        const done = at >= 0 && i < at, cur = i === at;
        return (
          <li key={s} className="flex items-center gap-3">
            <span className="flex items-center gap-2">
              <span className={cn('grid size-6 shrink-0 place-items-center rounded-full text-xs font-semibold', done ? 'bg-ok text-white' : cur ? 'bg-brand-600 text-white' : 'bg-surface-3 text-ink-500')}>
                {done ? <Icon name="check" className="size-3.5 stroke-[2.5]" /> : <span className="num">{i + 1}</span>}
              </span>
              <span className={cn('text-sm', cur ? 'font-medium text-ink-950' : done ? 'text-ink-800' : 'text-ink-500')}>{s === 'documents' ? 'Documents ready' : PACK_STATUS[s]}</span>
            </span>
            {i < flow.length - 1 && <span className="h-px w-6 bg-line-strong max-sm:hidden" aria-hidden="true" />}
          </li>
        );
      })}
    </ol>
  );
}

/** Records the day the signed application was given to the bank. There is no way back, so it says what it locks. */
function GiveToBank({ pack, line, bankName }: { pack: Pack; line?: PlanLine; bankName: string }) {
  const { act, busy } = useWork();
  const today = todayIso();
  const early = !!line?.date && today < line.date;
  const [open, setOpen] = useState(false);
  const [on, setOn] = useState(early ? '' : today);
  const [tried, setTried] = useState(false);
  const until = line?.quote?.validUntil;
  const error = !on ? 'Enter the day the documents were given to the bank.' : on > today ? 'The day cannot be in the future.'
    : line?.date && on < line.date ? `The LC must not go before the planned LC date, ${when(line.date)}. Ask finance to change the LC date first.`
      : until && on > until ? `The funding quote ended on ${when(until)}. Finance must give a new quote first.` : undefined;
  const save = async () => {
    setTried(true);
    if (error) return;
    if (await act({ type: 'giveToBank', line: pack.line, date: on }, `${line?.name ?? 'The LC'} is given to the bank and locked`)) setOpen(false);
  };
  return (<>
    <Button variant="primary" icon="check" onClick={() => { setOpen(true); setTried(false); }}>Record as given to bank</Button>
    <Dialog open={open} onOpenChange={setOpen} title="Record as given to bank" description={<>Use this after the signed documents are given to <strong>{bankName}</strong>. The LC line is then locked, and this cannot be undone.</>}
      footer={<><Button onClick={() => setOpen(false)}>Cancel</Button><Button variant="primary" icon="lock" busy={busy} onClick={save}>Record and lock</Button></>}>
      <Field label="Date given to the bank" hint={line?.date ? `Planned LC date: ${when(line.date)}` : undefined} error={tried || (on && error) ? error : undefined}>
        {(id, d) => <DateInput id={id} aria-describedby={d} invalid={tried && !!error} value={on} onChange={setOn} className="max-w-48" />}
      </Field>
    </Dialog>
  </>);
}

function RecordLc({ pack, bankName }: { pack: Pack; bankName: string }) {
  const { act, busy } = useWork();
  const [open, setOpen] = useState(false);
  const [no, setNo] = useState('');
  const [on, setOn] = useState('');
  const [tried, setTried] = useState(false);
  const noBad = !/^[A-Z0-9/.-]{4,24}$/.test(no.trim().toUpperCase());
  const onBad = !on || on > todayIso();
  const save = async () => {
    setTried(true);
    if (noBad || onBad) return;
    if (await act({ type: 'recordLc', line: pack.line, lcNo: no.trim().toUpperCase(), issuedOn: on }, `LC ${no.trim().toUpperCase()} recorded`, { description: 'It shows as issued in the LC register.' })) setOpen(false);
  };
  return (<>
    <Button variant="primary" icon="file-check" onClick={() => { setOpen(true); setTried(false); }}>Record LC number from bank</Button>
    <Dialog open={open} onOpenChange={setOpen} title="Record the LC number" description={`Type the LC number and the issue date from the issue advice of ${bankName}.`}
      footer={<><Button onClick={() => setOpen(false)}>Cancel</Button><Button variant="primary" busy={busy} onClick={save}>Save LC number</Button></>}>
      <div className="space-y-4">
        <Field label="LC number" hint="As the bank wrote it: 4 to 24 letters, digits, slashes, dots or dashes." error={tried && noBad ? 'Enter the LC number as the bank wrote it.' : undefined}>
          {(id, d) => <Input id={id} aria-describedby={d} autoFocus invalid={tried && noBad} value={no} onChange={(e) => setNo(e.target.value)} className="font-mono uppercase" />}
        </Field>
        <Field label="Issue date" error={tried && onBad ? (on ? 'The issue date cannot be in the future.' : 'Enter the date the bank issued the LC.') : undefined}>
          {(id, d) => <DateInput id={id} aria-describedby={d} invalid={tried && onBad} value={on} onChange={setOn} className="max-w-48" />}
        </Field>
      </div>
    </Dialog>
  </>);
}

/** The email copy for the bank, from the "LC pack to bank" template when it exists. */
function usePackEmail(pack: Pack): EmailDraft {
  const { t, me } = useWork();
  const { supplier, commodity, bank } = useLookups();
  const tpl = useTemplates().data?.find((x) => x.id === 'pack');
  const b = bank(pack.bank);
  const vals: Record<string, string> = {
    trade: t.id, supplier: supplier.name, commodity: commodity.name, qty: fmt(pack.qty), amount: fmt(pack.amount),
    tenor: pack.tenorDays != null ? `${pack.tenorDays} days` : '', bank_contact: `${b.name} trade desk`, account: '', contract: t.contractNo ?? '', vessel: pack.vessel ?? '',
    bank: b.name, currency: 'USD', shipment_to: latestShipment(t), user: me?.name ?? t.owner,
  };
  // A field the system cannot fill stays in braces, so the user sees it and types the value. Only the
  // account number, which is not held in the system, is left out: the sentence reads well without it.
  const fill = (s: string) => s.replace(/\{([^{}]+)\}/g, (all, k: string) => vals[k] || (k === 'account' ? '' : all)).replace(/[ \t]{2,}/g, ' ').replace(/ ([.,])/g, '$1');
  const attachments = pack.docs.filter((d) => d.state !== 'byHand').map((d) => `${d.name}.${d.pdfFileId || !d.wordFileId ? 'pdf' : 'docx'}`);
  return {
    to: b.email, cc: '', attachments,
    subject: tpl ? fill(tpl.subject) : `LC application: ${t.id} - ${supplier.name} - USD ${fmt(pack.amount)}`,
    body: tpl ? fill(tpl.body) : `Dear Sir or Madam,\n\nPlease find attached a copy of our LC application for USD ${fmt(pack.amount)} in favour of ${supplier.name}, with the supporting documents.\n\nRegards,\n${me?.name ?? t.owner}\nEmami Agrotech Ltd`,
  };
}

/** Whether the documents are complete enough to leave the house. The server checks the same again. */
const isReady = (p: Pack) => (p.needsCheck ? p.state === 'approved' : (p.state === 'documents' || p.state === 'submitted' || p.state === 'approved') && !p.problems.length) && !p.blocks.length;

/** The action bar of the open application: where it stands on the left, its one next step on the right. */
export function PackBar({ pack, line, next }: { pack: Pack; line?: PlanLine; next?: { label: string; go: () => void } }) {
  const { t, act, busy, confirm, me, canEdit } = useWork();
  const b = useLookups().bank(pack.bank);
  const name = line?.name ?? b.short;
  const [mail, setMail] = useState(false);
  const email = usePackEmail(pack);
  const exp = useExportView();
  const canMail = useAccess('go_ahead').canEdit && !!line && (isReady(pack) || pack.state === 'given' || pack.state === 'issued') && pack.docs.some((d) => d.pdfFileId || d.wordFileId);
  const tooEarly = !!line?.date && todayIso() < line.date;
  const canAct = canEdit && !!line;
  const isMe = (who?: string | null) => !!who && (who === me?.name || who === me?.id);
  const mine = isMe(pack.preparedBy) || isMe(pack.submittedBy);
  const working = pack.state === 'draft' || pack.state === 'documents';
  const canDecide = canAct && pack.state === 'submitted' && !mine;
  const canReturn = canDecide || (canAct && pack.state === 'approved');
  const on = { line: pack.line };
  const more: BarAction[] = [
    { label: 'Export to Excel', icon: 'excel', disabled: exp.isPending, onClick: () => exp.mutate(['pack', { trade: t.id, line: pack.line, lc: pack.id, ...(pack.bank ? { bank: pack.bank } : {}) }], { onSuccess: exported, onError: notifyError }) },
    ...(canMail ? [{ label: 'Email a copy', icon: 'mail' as const, onClick: () => (tooEarly ? notify(`A copy can go to the bank from the LC date, ${when(line?.date)}.`, { kind: 'error' }) : setMail(true)) }] : []),
    ...(canReturn ? [{ label: 'Return for changes', icon: 'undo' as const, danger: true, onClick: () => confirm({ title: `Return the LC application of ${name} for changes?`, body: pack.state === 'approved' ? 'The approval is taken back. The preparer changes the application and submits it again.' : 'The application goes back to the preparer, who changes it and submits it again.', confirm: 'Return for changes', reasonLabel: 'What must be changed?', danger: true },
      (reason) => act({ type: 'returnPack', ...on, reason }, `The LC application of ${name} is returned for changes`)) }] : []),
  ];
  return (
    <ActionBar tone={pack.state === 'issued' ? 'ok' : undefined} more={more} status={statusLine(pack, name, b.short, mine, canAct)}>
      {canAct && pack.state === 'draft' && (
        <Button variant="primary" icon="file" busy={busy} disabled={pack.blocks.length > 0} title={pack.blocks.length ? pack.blocks.join(' ') : undefined}
          onClick={() => act({ type: 'generatePack', ...on }, `The ${b.short} documents are made`, { description: 'Check them in the Documents tab.' })}>Make {b.short} documents</Button>)}
      {canAct && pack.state === 'documents' && pack.needsCheck && (
        <Button variant="primary" icon="send" busy={busy} disabled={pack.blocks.length > 0 || pack.problems.length > 0} onClick={() => act({ type: 'submitPack', ...on }, `The LC application of ${name} is submitted for approval`, { description: 'A different user with LC rights approves it.' })}>Submit for approval</Button>)}
      {canDecide && (
        <Button variant="primary" icon="check" onClick={() => confirm({ title: `Approve the LC application of ${name}?`, body: `You approve the LC application for ${usd(pack.amount)}. It can then be printed, signed and given to ${b.name}.`, confirm: 'Approve', icon: 'check' },
          () => act({ type: 'approvePack', ...on }, `The LC application of ${name} is approved`))}>Approve</Button>)}
      {canAct && !(pack.needsCheck && working) && isReady(pack) && <GiveToBank pack={pack} line={line} bankName={b.name} />}
      {canAct && pack.state === 'given' && <RecordLc pack={pack} bankName={b.name} />}
      {(pack.state === 'issued' || (pack.state === 'given' && !canAct)) && next && <Button variant="primary" iconRight="arrow-right" onClick={next.go}>Next LC, {next.label}</Button>}
      {canMail && <EmailDrawer open={mail} onOpenChange={setMail} title={`Copy of the LC documents to ${b.name}`} sendLabel="Send copy" draft={email}
        send={(e) => act({ type: 'emailPack', ...on, email: e }, `A copy is sent to ${b.short}`, { description: 'The email is in the trade mailbox, sent items. The status of the LC does not change.' })} />}
    </ActionBar>
  );
}

/** One short line for the action bar: where the application stands and what to do next. */
function statusLine(pack: Pack, name: string, bank: string, mine: boolean, canAct: boolean): string {
  switch (pack.state) {
    case 'draft': return pack.blocks.length ? `${name} is a draft. ${plural(pack.blocks.length, 'point')} still open before the documents can be made.` : canAct ? `${name} is a draft. The ${bank} documents can be made now.` : `${name} is a draft.`;
    case 'documents': return pack.blocks.length || pack.problems.length ? `The documents of ${name} are made. ${plural(pack.blocks.length + pack.problems.length, 'point')} still open.`
      : pack.needsCheck ? `The documents of ${name} are ready. A second person must approve them.` : `The documents of ${name} are ready. Print them, have them signed and give them to the bank.`;
    case 'submitted': return !canAct ? `${name} waits for approval.` : mine ? `${name} waits for approval by a different user.` : `${name} waits for your approval.`;
    case 'approved': return pack.blocks.length ? `${name} is approved, but ${plural(pack.blocks.length, 'point')} came up since.` : `${name} is approved. Print the documents, have them signed and give them to the bank.`;
    case 'given': return canAct ? `${name} is with the bank. Record the LC number when the bank issues the LC.` : `${name} is with the bank.`;
    case 'issued': return `${name} is issued.`;
    default: return `${name} is in progress.`;
  }
}

const List = ({ items }: { items: string[] }) => <ul className="mt-1 list-disc space-y-1 pl-5">{items.map((x) => <li key={x}>{x}</li>)}</ul>;

function Notices({ pack, line }: { pack: Pack; line?: PlanLine }) {
  const { me, canEdit } = useWork();
  const b = useLookups().bank(pack.bank);
  const out: React.ReactNode[] = [];
  const working = pack.state === 'draft' || pack.state === 'documents';
  const lockedText = `The LC application was given to ${b.name} on ${when(pack.givenOn ?? line?.givenOn)}${pack.givenBy ? ` by ${pack.givenBy}` : ''}. ${line ? 'This LC line is locked.' : ''}`;
  if (pack.sendFailure) out.push(<Callout key="fail" tone="bad" title="The email copy to the bank was not sent">{pack.sendFailure.replace(/\.$/, '')}. Nothing reached {b.name} by email. You can send the copy again.</Callout>);
  if (working && pack.returnReason) out.push(<Callout key="ret" tone="warn" title={pack.decidedBy ? `Returned by ${pack.decidedBy}: ${pack.returnReason}` : pack.returnReason}>{canEdit ? 'Make the changes, then make the documents again.' : 'The preparer changes the application.'}{pack.decidedAt ? ` Returned on ${when(pack.decidedAt)}.` : ''}</Callout>);
  if (pack.blocks.length) out.push(<Callout key="blocks" tone="warn" title={pack.state === 'draft' ? 'The documents cannot be made yet' : 'The LC application cannot go to the bank yet'}><List items={pack.blocks} /></Callout>);
  if (working) {
    const open = pack.problems.filter((x) => !pack.blocks.includes(x));
    if (open.length) out.push(<Callout key="miss" tone="info" title={`${plural(open.length, 'thing')} to finish on this application`}><List items={open} /></Callout>);
    else if (!pack.blocks.length && pack.state === 'documents') out.push(<Callout key="ok" tone="ok" title="Everything required is filled">{pack.needsCheck ? 'Check the documents, then submit them for approval.' : `Check the documents, print them and have them signed. Record the day when they are given to ${b.name}.`}</Callout>);
  }
  if (pack.state === 'submitted') out.push(<Callout key="sub" tone="info" title={`Submitted for approval by ${pack.submittedBy ?? NR} on ${when(pack.submittedAt)}`}>{!canEdit ? 'A user with LC rights approves it or returns it for changes.' : pack.submittedBy === me?.name || pack.preparedBy === me?.name ? 'A different user with LC rights must approve it or return it.' : 'Check the fields, declarations and documents, then approve the application or return it for changes.'}</Callout>);
  if (pack.state === 'approved') out.push(<Callout key="app" tone="info" title={`Approved by ${pack.decidedBy ?? NR} on ${when(pack.decidedAt)}`}>Print the documents, have them signed and give them to {b.name}. Then record the day here.</Callout>);
  if (pack.state === 'given') out.push(<Callout key="given" tone="info" icon="lock" title="Given to the bank">{lockedText} When the bank issues the LC, the LC number and the issue date are recorded here.</Callout>);
  if (pack.state === 'issued') out.push(<Callout key="iss" tone="ok" title={`LC ${pack.lcNo ?? ''} issued on ${when(pack.issuedOn)}`}>{pack.givenOn || line?.givenOn ? `${lockedText} ` : ''}The LC is in the LC register. Amendments are handled outside the system.</Callout>);
  if (pack.sentAt) out.push(<p key="copy" className="text-sm text-ink-600">A copy was emailed to {b.name} on {when(pack.sentAt)}{pack.sentBy ? ` by ${pack.sentBy}` : ''}.</p>);
  return out.length ? <div className="space-y-3">{out}</div> : null;
}

/** What the application is built from, with what is still open. */
function BuiltFrom({ pack, line }: { pack: Pack; line: PlanLine }) {
  const { t, m } = useWork();
  const items: [string, boolean, string][] = [
    ['Supplier', !!m.suppliers.find((s) => s.id === t.supplier), 'not in the supplier master yet'],
    ['Trade confirmation', t.status[1] === 'done' || t.status[1] === 'skipped', 'not confirmed yet'],
    ['Contract', t.status[2] === 'done', 'not approved yet'],
    ['Vessel', t.status[3] === 'done' && !!pack.vessel, pack.vessel ? 'not approved yet' : 'not known yet'],
    [line.date ? `LC date ${when(line.date)}` : 'LC date', !!line.date, 'not known yet'],
    [line.payment.kind ? `Payment ${payText(line.payment)}` : 'Payment', !!line.payment.kind, 'not known yet'],
    ['Funding quote', !!line.quote?.goAhead, line.quote ? 'waits for the go-ahead' : 'not received yet'],
  ];
  return (
    <div className="border-t border-line px-5 py-3">
      <div className="mb-2 text-xs text-ink-500">Built from</div>
      <ul className="flex flex-wrap gap-2">{items.map(([label, ok, why]) => <li key={label}><Badge tone={ok ? 'ok' : 'warn'} icon={ok ? 'check' : 'clock'}>{ok ? label : `${label}, ${why}`}</Badge></li>)}</ul>
    </div>
  );
}

export function PackPanel({ pack, line }: { pack: Pack; line?: PlanLine }) {
  const { t, canEdit } = useWork();
  const b = useLookups().bank(pack.bank);
  const fields = pack.swift;
  const [tab, setTab] = useState('fields');
  const hidden = !useAccess('financing').canView;
  const editable = canEdit && !!line && (pack.state === 'draft' || pack.state === 'documents');
  const imo = t.nominations.find((n) => n.status === 'approved' && n.vesselName === pack.vessel)?.imo;
  const declMissing = openDeclarations(pack);
  const docsMissing = pack.generatedAt ? pack.docs.filter((d) => d.state === 'missing' || d.pdfMissing).length : 0;
  return (
    <div className="space-y-6">
      <Card>
        <h3 className="flex flex-wrap items-center gap-2 border-b border-line px-5 py-3.5 text-md font-semibold">{b.name}{line && <span className="font-normal text-ink-600">{line.name}</span>}<Badge tone={packTone(pack)}>{packStatus(pack)}</Badge></h3>
        <div className="grid grid-cols-2 gap-x-6 gap-y-4 px-5 py-4 md:grid-cols-4">
          <Fact label="Quantity"><span className="num">{fmt(pack.qty)} MT</span></Fact>
          <Fact label="LC amount"><span className="num">{usd(pack.amount)}</span></Fact>
          <Fact label="Payment">{line ? payText(line.payment) : show(pack.tenorDays, (x) => `${x} days`)}</Fact>
          <Fact label="LC date">{line?.date ? when(line.date) : NR}</Fact>
          <Fact label="Vessel">{pack.vessel ? `${pack.vessel}${imo ? `, IMO ${imo}` : ''}` : 'Not known yet'}</Fact>
          <Fact label="Funding code">{hidden ? 'Hidden' : show(pack.fundingCode)}</Fact>
          <Fact label="Documents made">{pack.generatedAt ? when(pack.generatedAt) : 'Not yet'}</Fact>
          <Fact label="Made by">{pack.preparedBy ?? 'Not yet'}</Fact>
          <div className="col-span-2 md:col-span-4"><Fact label="Amount in words">{pack.amountWords}</Fact></div>
        </div>
        {line && !line.locked && <BuiltFrom pack={pack} line={line} />}
        <div className="border-t border-line px-5 py-3"><Lifecycle pack={pack} /></div>
      </Card>
      <Notices pack={pack} line={line} />
      <Tabs label={`${b.short} LC application`} value={tab} onChange={setTab} tabs={[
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
