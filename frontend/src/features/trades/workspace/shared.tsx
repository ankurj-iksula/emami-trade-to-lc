// Purpose: pieces shared by the steps. EmailDrawer: every email the system sends (a quote request to a bank and the copy of the LC documents
// only) is shown in full and can be changed before it goes. The review pieces of steps 1 to 3: one
// extracted field with its confidence, "Not found" state, edit, undo and check; the read method of a
// stored document; and the banner for a revised TC or contract (Q1, Q5).
// Rule: nothing here sends or offers to send an email to a broker, seller or supplier (Q-P-X20-1).
import { useEffect, useState, type ReactNode } from 'react';
import { useMails } from '@/api';
import { byRef } from '@/api/domain';
import { fieldLabel, NOT_GIVEN } from '@/api/rules/fields';
import type { EmailDraft, FieldDoc, StoredDoc, TcField, TradeDetail } from '@/api/types';
import { Button, IconButton, LinkButton } from '@/components/ui/Button';
import { Card, CardHeader } from '@/components/ui/Card';
import { Badge, Callout, Confidence, StateText } from '@/components/ui/display';
import { Field, Input, Segmented, Select, Textarea } from '@/components/ui/form';
import { OpenFile as OpenFileButton } from '@/components/ui/files';
import { Icon } from '@/components/ui/Icon';
import { Drawer } from '@/components/ui/overlay';
import { cn } from '@/lib/cn';
import { when } from '@/lib/format';
import { useWork } from './context';

/** Latest day of shipment for an email: from the contract when it was read there, else the end of the trade's period. */
export const latestShipment = (t: TradeDetail) => t.contractFields.find((f) => f.key === 'latestShipment' && f.found !== false)?.value?.trim() || (t.shipment.split(' to ').at(-1)?.trim() ?? '');

/** Merge fields still in braces: the system had no value for them. */
const unfilledIn = (e: Pick<EmailDraft, 'subject' | 'body'>) => [...new Set(`${e.subject} ${e.body}`.match(/\{[^{}]+\}/g) ?? [])];

const EMAIL_RE = /^[^\s@,]+@[^\s@,]+\.[^\s@,]+$/;

export function EmailDrawer({ open, onOpenChange, title, draft, note, send, sendLabel = 'Send email' }: { open: boolean; onOpenChange: (o: boolean) => void; title: string; draft: EmailDraft; note?: ReactNode; send: (d: EmailDraft) => Promise<boolean>; sendLabel?: string }) {
  const [d, setD] = useState(draft);
  const [tried, setTried] = useState(false);
  const [busy, setBusy] = useState(false);
  useEffect(() => { if (open) { setD(draft); setTried(false); } }, [open, draft]);
  const toBad = !EMAIL_RE.test(d.to.trim());
  const ccBad = !!d.cc.trim() && d.cc.split(/[;,]/).some((x) => x.trim() && !EMAIL_RE.test(x.trim()));
  const left = unfilledIn(d);
  const leftText = `The email still has ${left.join(', ')}. Type the value in its place, or delete it.`;
  const inSubject = /\{[^{}]+\}/.test(d.subject);
  const go = async () => {
    setTried(true);
    if (toBad || ccBad || !d.subject.trim() || left.length) return;
    setBusy(true); const ok = await send(d); setBusy(false);
    if (ok) onOpenChange(false);
  };
  return (
    <Drawer open={open} onOpenChange={onOpenChange} title={title} description="Check the email. You can change any part before it is sent from the trade mailbox."
      footer={<><Button onClick={() => onOpenChange(false)}>Cancel</Button><Button variant="primary" icon="send" busy={busy} onClick={go}>{sendLabel}</Button></>}>
      <div className="space-y-4">
        {note}
        <Field label="To" error={tried && toBad ? 'Enter one valid email address.' : undefined}>{(id, x) => <Input id={id} aria-describedby={x} invalid={tried && toBad} value={d.to} onChange={(e) => setD({ ...d, to: e.target.value })} />}</Field>
        <Field label="Copy to" error={tried && ccBad ? 'One of these addresses is not valid.' : undefined}>{(id, x) => <Input id={id} aria-describedby={x} invalid={tried && ccBad} placeholder="Optional. Separate addresses with commas." value={d.cc} onChange={(e) => setD({ ...d, cc: e.target.value })} />}</Field>
        <Field label="Subject" error={tried && !d.subject.trim() ? 'Enter a subject.' : tried && inSubject ? leftText : undefined}>{(id, x) => <Input id={id} aria-describedby={x} invalid={tried && (!d.subject.trim() || inSubject)} value={d.subject} onChange={(e) => setD({ ...d, subject: e.target.value })} />}</Field>
        <Field label="Message" error={tried && left.length > 0 && !inSubject ? leftText : undefined}>{(id, x) => <Textarea id={id} aria-describedby={x} rows={14} value={d.body} onChange={(e) => setD({ ...d, body: e.target.value })} />}</Field>
        {d.attachments.length > 0 && (
          <div>
            <div className="mb-1.5 text-sm font-medium text-ink-800">Attachments ({d.attachments.length})</div>
            <ul className="divide-y divide-line overflow-hidden rounded-md border border-line bg-surface-2">{d.attachments.map((a) => <li key={a} className="flex min-w-0 items-center gap-2 px-3 py-1.5 text-sm"><Icon name="file" className="shrink-0 text-ink-500" /><span className="min-w-0 truncate">{a}</span></li>)}</ul>
          </div>
        )}
      </div>
    </Drawer>
  );
}

// ---- Reviewed fields (TC, contract, Q88) ------------------------------------------------------

const DOC_NAME: Record<FieldDoc, string> = { tc: 'TC', contract: 'contract', q88: 'Q88' };

/** How the system read a stored document (S1-D01, S2-D01, P-X23). */
export function readMethod(d: StoredDoc): string {
  if (d.source === 'upload') return d.scanned ? 'Uploaded by hand, read with OCR (scanned)' : 'Uploaded by hand, read from the file';
  if (d.source === 'body') return 'Terms read from the email body. No PDF attached';
  if (d.source === 'docx') return 'Read from the Word file';
  if (d.scanned || d.source === 'image') return 'Read with OCR (scanned)';
  return 'Read from PDF';
}

interface RowProps {
  doc: FieldDoc; f: TcField; editable: boolean; required?: boolean;
  /** Text shown for a stored value (for example a master id shown as its name). */
  display?: (v: string) => string;
  /** A custom editor in place of the text box (for example a list of master records). */
  editor?: (value: string, set: (v: string) => void) => ReactNode;
  /** Extra line under the value. */
  extra?: ReactNode;
  /** Text for an empty value and the line under it, when "Not found" does not fit (a choice from a master). */
  empty?: { text: string; hint?: string };
  /** The value is chosen by the user (a master record), not read from the document. */
  choice?: boolean;
  /** An empty value needs nothing from the user any more, so it is shown quietly and not counted. */
  settled?: boolean;
  /** For a choice: the master record the system suggests, with its name. One click uses it. */
  suggest?: { value: string; name: string };
  /** The vessel nomination the field belongs to (doc 'q88'); sent with every change. */
  nomination?: string;
}

/** One extracted field: value, confidence, not found state, how it was read, and the user's actions. */
export function FieldRow({ doc, f, editable, required, display = (v) => v, editor, extra, empty, choice, settled, suggest, nomination }: RowProps) {
  const { th, act, busy } = useWork();
  const [edit, setEdit] = useState<string | null>(null);
  const label = fieldLabel(doc, f.key);
  const on = { doc, key: f.key, ...(nomination ? { nomination } : {}) };
  // Every vessel value must be filled: the document's value, or "Not given" when it states none.
  const canBeNotGiven = doc === 'q88' && !choice;
  const set = (value: string) => act({ type: 'editField', ...on, value }, `${label} changed`, { undo: choice && f.value ? { type: 'editField', ...on, value: f.value } : { type: 'revertField', ...on } });
  const save = async () => {
    if (edit == null) return;
    const v = edit.trim();
    if (v && v !== f.value) await set(v);
    setEdit(null);
  };
  const diffOpen = f.bodyValue != null && !f.checked;
  const blocking = !!required && !f.value && !f.manual;
  const checkedMark = <span className="inline-flex h-8 items-center gap-1 text-sm font-medium text-ok"><Icon name="check" />Checked</span>;
  return (
    <li data-open={(!f.checked && !settled) || undefined} className={cn('grid grid-cols-[minmax(0,1fr)] gap-x-3 gap-y-1.5 border-b border-line px-5 py-3 last:border-b-0 sm:grid-cols-[11rem_minmax(0,1fr)_3.5rem_2rem_10rem] sm:items-start',
      blocking ? 'bg-bad-soft/60' : diffOpen && 'bg-warn-soft/40')}>
      <div className="flex min-w-0 items-start gap-2 pt-0.5 text-sm text-ink-600">
        <span aria-hidden="true" className={cn('mt-1.5 size-1.5 shrink-0 rounded-full', f.checked || settled ? 'bg-transparent max-sm:hidden' : 'bg-warn-dot')} />
        <span className="min-w-0">
          {label}{!f.checked && !settled && <span className="sr-only"> (to check)</span>}
          {blocking && <span className="block text-xs font-medium text-bad">Required</span>}
        </span>
      </div>
      {edit != null ? (
        <div className="flex min-w-0 flex-wrap gap-2">
          <div className="min-w-0 flex-1 basis-48">
            {editor ? editor(edit, setEdit) : <Input autoFocus aria-label={`Value for ${label}`} value={edit} onChange={(e) => setEdit(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') void save(); if (e.key === 'Escape') setEdit(null); }} />}
          </div>
          <Button size="sm" variant="ghost" onClick={() => setEdit(null)}>Cancel</Button>
          <Button size="sm" busy={busy} disabled={!edit.trim()} onClick={() => void save()}>Save</Button>
        </div>
      ) : (
        <div className="min-w-0">
          {f.value ? <div className="break-words text-base font-medium text-ink-950">{display(f.value)}</div>
            : settled ? <div className="text-base text-ink-500">{empty?.text}</div>
            : <StateText tone={required ? 'bad' : 'warn'}>{empty?.text ?? `Not found in the ${DOC_NAME[doc]}`}</StateText>}
          {(f.manual || f.worked) && <div className="mt-1 flex flex-wrap items-center gap-2">
            {f.manual && <Badge tone="neutral" icon="edit">Entered by hand</Badge>}
            {f.worked && <Badge tone="warn">Worked out, not read</Badge>}
          </div>}
          {f.worked && f.raw && <div className="mt-1 text-sm text-ink-600">Worked out from &quot;{f.raw}&quot; in the {DOC_NAME[doc]}. Check the date.</div>}
          {f.edited && <div className="mt-1 text-sm text-ink-500">Changed from <span className="line-through">{f.original ? display(f.original) : 'empty'}</span>{f.editedBy && <> by {f.editedBy}{f.editedAt && <>, {when(f.editedAt)}</>}</>}</div>}
          {f.manual && !f.edited && f.editedBy && <div className="mt-1 text-sm text-ink-500">Typed by {f.editedBy}{f.editedAt && <>, {when(f.editedAt)}</>}</div>}
          {f.raw && !f.worked && !f.edited && !choice && <div className="mt-1 text-sm text-ink-500">Read as: {f.raw}</div>}
          {!f.value && !f.manual && !(empty && !empty.hint) && <div className="mt-1 text-sm text-ink-600">{empty ? empty.hint : canBeNotGiven ? (editable ? `Type it from the original document. If the document does not say, choose ${NOT_GIVEN}.` : 'The document does not give it.') : required ? 'Type it from the original document. You cannot confirm without it.' : editable ? 'Type it if the document gives it, or confirm that it is not there.' : 'The document does not give it.'}</div>}
          {f.bodyValue != null && (diffOpen ? (
            <div className="mt-2 text-sm text-ink-800">
              <StateText tone="warn">The email body and the PDF differ</StateText>
              <dl className="mt-1.5 grid grid-cols-[6.5rem_minmax(0,1fr)] gap-x-3 gap-y-1">
                <dt className="text-ink-500">PDF</dt><dd className="font-medium text-ink-950">{display(f.original)}</dd>
                <dt className="text-ink-500">Email body</dt><dd className="font-medium text-ink-950">{display(f.bodyValue)}</dd>
              </dl>
              <p className="mt-1.5 text-ink-600">The PDF value is used until you pick one.</p>
              {editable && <div className="mt-2 flex flex-wrap gap-2">
                <Button size="sm" onClick={() => act({ type: 'pickValue', ...on, from: 'pdf' }, `PDF value used for ${label}`)}>Use the PDF value</Button>
                <Button size="sm" onClick={() => act({ type: 'pickValue', ...on, from: 'body' }, `Email body value used for ${label}`)}>Use the email body value</Button>
              </div>}
            </div>
          ) : <div className="mt-1 text-sm text-ink-500">The email body said {display(f.bodyValue)}. The PDF said {display(f.original)}. {f.value === f.bodyValue ? 'The email body value is used.' : 'The PDF value is used.'}</div>)}
          {!f.value && suggest && <div className="mt-1 text-sm text-ink-600">Suggested from the nomination: <span className="font-medium text-ink-950">{suggest.name}</span></div>}
          {extra}
        </div>
      )}
      <div className="flex flex-wrap items-center justify-end gap-2 sm:contents">
        <div className="flex h-8 items-center sm:justify-self-end">{f.found && <Confidence value={f.confidence} thresholds={th} checked={f.checked} />}</div>
        <div className="flex h-8 items-center sm:justify-self-center">
          {editable && edit == null && (f.edited || f.manual
            ? <IconButton size="sm" icon="undo" label={`Undo change to ${label}`} onClick={() => act({ type: 'revertField', ...on }, `${label} restored`)} />
            : <IconButton size="sm" icon="edit" label={`${choice ? (f.value ? 'Change' : 'Choose') : f.value ? 'Edit' : 'Type'} ${label}`} onClick={() => setEdit(f.value || suggest?.value || '')} />)}
        </div>
        <div className="flex h-8 items-center sm:justify-self-end">
          {f.checked ? checkedMark
            : !editable || edit != null || diffOpen ? null
            : !f.value && choice ? suggest && <Button size="sm" busy={busy} onClick={() => void set(suggest.value)}>Use {suggest.name}</Button>
            : !f.value && canBeNotGiven ? <Button size="sm" busy={busy} onClick={() => void set(NOT_GIVEN)}>{NOT_GIVEN}</Button>
            : (f.value || !required) && <Button size="sm" onClick={() => act({ type: 'checkField', ...on })}><Icon name="check" className="text-ok" />{f.value ? 'Check' : 'Not in the document'}</Button>}
        </div>
      </div>
    </li>
  );
}

/** A card of extracted fields in their groups, with a filter for the fields still to check. */
export function FieldCard({ title, doc, fields, editable, order, row, actions, meta }: {
  title: string; doc: FieldDoc; fields: TcField[]; editable: boolean; order?: readonly string[];
  row?: (f: TcField) => Partial<RowProps>; actions?: ReactNode; meta?: ReactNode;
}) {
  const [show, setShow] = useState('all');
  const counted = fields.filter((f) => !row?.(f).settled);
  const open = counted.filter((f) => !f.checked);
  const notFound = counted.filter((f) => !f.value && !row?.(f).choice).length;
  const list = show === 'open' ? open : fields;
  const groups = [...new Set([...(order ?? []), ...fields.map((f) => f.group)])].filter((g) => fields.some((f) => f.group === g));
  return (
    <Card>
      <CardHeader level={3} title={title} meta={meta ?? <span className="inline-flex flex-wrap items-center gap-2 text-ink-600">{counted.length - open.length} of {counted.length} checked{notFound > 0 && <Badge tone="warn">{notFound} not found</Badge>}</span>}
        actions={<>{actions}<Segmented label={`${title}: which fields`} value={show} onChange={setShow} options={[{ value: 'all', label: 'All' }, { value: 'open', label: 'To check', count: open.length }]} /></>} />
      {list.length === 0 ? <div className="flex items-center gap-2 px-5 py-6 text-base text-ok"><Icon name="check" />Every field is checked.</div> :
        groups.map((g) => {
          const rows = list.filter((f) => f.group === g);
          return rows.length ? (
            <div key={g}>
              <div className="border-b border-line bg-surface-2 px-5 py-2 text-xs font-semibold text-ink-600">{g}</div>
              <ul>{rows.map((f) => <FieldRow key={f.key} doc={doc} f={f} editable={editable} {...row?.(f)} />)}</ul>
            </div>
          ) : null;
        })}
    </Card>
  );
}

/** A select of master records used as a field editor. */
export function MasterSelect({ label, value, onChange, options }: { label: string; value: string; onChange: (v: string) => void; options: { value: string; label: string }[] }) {
  return <Select label={label} value={value} onChange={onChange} options={options} placeholder="Choose one" />;
}

/** How the choice from the commodity master is shown and changed. It is made in step 1, or in step 2
 *  for a contract with no TC. The system may suggest a record; a user chooses it (Q-S1-F02-1). */
export function useCommodityRow(doc: 'tc' | 'contract', closed: boolean): (f: TcField) => Partial<RowProps> {
  const { m, act, readOnly } = useWork();
  const name = (id: string) => byRef(m.commodities, id)?.name ?? id;
  const options = m.commodities.map((c) => ({ value: c.id, label: c.code ? `${c.name} (${c.code})` : c.name }));
  return (f) => ({
    required: !closed,
    display: name,
    choice: true,
    settled: closed && !f.value,
    empty: closed ? { text: 'No commodity was chosen for this trade' } : { text: 'Not chosen yet', hint: options.length ? `Choose the commodity from the commodity master. You cannot ${doc === 'tc' ? 'confirm' : 'approve'} without it.` : 'The commodity master is empty. Ask an administrator to add the commodity first (Admin, Commodities).' },
    editor: (v, set) => <MasterSelect label={fieldLabel(doc, f.key)} value={v} onChange={set} options={options} />,
    extra: !closed && !f.value && f.raw ? (
      <div className="mt-2 flex flex-wrap items-center gap-2 text-sm text-ink-600">The system suggests {name(f.raw)}. You choose.
        {!readOnly && <Button size="sm" onClick={() => act({ type: 'editField', doc, key: f.key, value: f.raw! }, 'Commodity chosen', { undo: { type: 'revertField', doc, key: f.key } })}>Use the suggestion</Button>}
      </div>
    ) : undefined,
  });
}

/** The commodity choice of a contract with no TC, as a card of its own on step 2. */
export function CommodityCard({ f }: { f: TcField }) {
  const { t, readOnly } = useWork();
  const row = useCommodityRow('contract', t.status[2] === 'done');
  return (
    <Card>
      <CardHeader level={3} title="Commodity" meta="Reports group trades by the commodity you choose here." />
      <ul><FieldRow doc="contract" f={f} editable={!readOnly} {...row(f)} /></ul>
    </Card>
  );
}

/** A revised TC or contract is waiting next to the current one (Q1, Q5). Accepting reopens the step. */
export function RevisionBanner({ kind }: { kind: 'tc' | 'contract' }) {
  const { t, act, confirm, canEdit } = useWork();
  const mails = useMails().data ?? [];
  const r = t.pendingRevision;
  if (!r || r.kind !== kind) return null;
  const mail = mails.find((m) => m.id === r.mailId);
  const what = kind === 'tc' ? 'TC' : 'contract';
  const step = kind === 'tc' ? 1 : 2;
  const changes = r.changes ?? [];
  const n = changes.length;
  // A document that was rejected and arrives again unchanged: the list of changes is there, but empty.
  const same = r.changes != null && n === 0;
  const summary = n ? `It changes ${n} ${n === 1 ? 'term' : 'terms'}: ${changes.map((c) => c.label).join(', ')}.` : same ? `It has the same values as the rejected ${what}.` : '';
  return (
    <div data-open>
    <Callout tone="warn" title={`A revised ${what} arrived on ${when(r.receivedAt)}`}>
      <p>It is held next to the current {what}. It does not replace the current {what} until you accept it.{r.waiting > 1 && ` ${r.waiting} revised documents wait on this trade. Decide this one first; the next one then opens here.`}</p>
      {n > 0 ? (
        <ul className="mt-2 space-y-1" aria-label={`Changes in the revised ${what}`}>
          {changes.map((c) => (
            <li key={c.key} className="grid gap-x-4 sm:grid-cols-[11rem_minmax(0,1fr)]">
              <span className="text-ink-600">{c.label}</span>
              <span className="min-w-0 break-words">{c.from ?? 'Not found yet'}, now <strong className="font-semibold text-ink-950">{c.to ?? 'not found'}</strong></span>
            </li>
          ))}
        </ul>
      ) : same ? (
        <p className="mt-2 font-medium">Same values as the rejected {what}.</p>
      ) : mail ? (
        <p className="mt-2 text-sm text-ink-600">The email says: {mail.body.split('\n').filter(Boolean).slice(1, 2).join(' ') || mail.subject}</p>
      ) : null}
      {mail && (n > 0 || same) && <p className="mt-2 text-sm text-ink-600">From the email: {mail.subject}</p>}
      {canEdit && (
        <div className="mt-3 flex flex-wrap gap-2">
          <Button variant="danger" onClick={() => confirm({ title: `Reject the revised ${what}?`, body: `The current ${what} stays as it is. The revised ${what} is kept in the mailbox. ${summary}`.trim(), confirm: 'Reject the revision', reasonLabel: 'Why are you rejecting it?', danger: true }, (reason) => act({ type: 'decideRevision', accept: false, reason, reading: r.reading }, `Revised ${what} rejected. The current ${what} stays.`))}>Reject the revision</Button>
          <Button variant="primary" onClick={() => confirm({ title: `Accept the revised ${what}?`, body: `${summary}${same ? '' : ' The revised values replace the current ones.'} Step ${step} and every later step open again and must be approved again. Nothing already sent to a bank is recalled.`.trim(), confirm: 'Accept and reopen', reasonLabel: 'Why are you accepting it?' }, (reason) => act({ type: 'decideRevision', accept: true, reason, reading: r.reading }, `Revised ${what} accepted. Step ${step} is open again.`))}>Accept the revision</Button>
        </div>
      )}
    </Callout>
    </div>
  );
}

/** The ActionBar status while a step cannot be approved: one reason in full, or a count of reasons
 *  with a link to the first row still open. The full list stays readable on hover and for screen readers. */
export function BlockerStatus({ items, what }: { items: string[]; what: string }) {
  if (items.length === 1) return <>{items[0]}</>;
  const show = () => {
    const el = document.querySelector<HTMLElement>('[data-open]');
    el?.scrollIntoView({ behavior: 'smooth', block: 'center' });
  };
  return (
    <span title={items.join(' ')}>
      {items.length} things to fix before you {what}. <LinkButton onClick={show}>Show</LinkButton>
      <span className="sr-only"> {items.join(' ')}</span>
    </span>
  );
}

/** The stored source document with how it was read and a button that opens the original. */
export function SourceDoc({ d, openLabel, extra }: { d: StoredDoc; openLabel: string; extra?: ReactNode }) {
  return (
    <Card className="flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-center sm:gap-4">
      <div className="flex min-w-0 items-start gap-4 sm:flex-1 sm:items-center">
        <span className="grid size-9 shrink-0 place-items-center rounded-md bg-surface-3 text-ink-600"><Icon name="file" /></span>
        <div className="min-w-0 flex-1">
          <div className="truncate text-base font-medium" title={d.source === 'body' ? undefined : d.fileName}>{d.source === 'body' ? 'Terms in the email body' : d.fileName}</div>
          <div className="text-sm text-ink-600">{readMethod(d)}. Received {when(d.receivedAt)}.</div>
          {extra}
        </div>
      </div>
      {d.source !== 'body' && <div className="grid sm:block"><OpenFileButton id={d.id} label={openLabel} /></div>}
    </Card>
  );
}
