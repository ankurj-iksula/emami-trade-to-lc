// Purpose: pieces shared by the steps. EmailDrawer: every email the system sends (RFQ and LC pack
// only) is shown in full and can be changed before it goes. The review pieces of steps 1 to 3: one
// extracted field with its confidence, "Not found" state, edit, undo and check; the read method of a
// stored document; and the banner for a revised TC or contract (Q1, Q5).
// Rule: nothing here sends or offers to send an email to a broker, seller or supplier (Q-P-X20-1).
import { useEffect, useState, type ReactNode } from 'react';
import { useMails } from '@/api';
import { fieldLabel } from '@/api/rules/fields';
import type { EmailDraft, FieldDoc, StoredDoc, TcField } from '@/api/types';
import { Button, IconButton } from '@/components/ui/Button';
import { Card, CardHeader } from '@/components/ui/Card';
import { Badge, Callout, Confidence, StateText } from '@/components/ui/display';
import { Field, Input, Segmented, Select, Textarea } from '@/components/ui/form';
import { OpenFile as OpenFileButton } from '@/components/ui/files';
import { Icon } from '@/components/ui/Icon';
import { Drawer } from '@/components/ui/overlay';
import { cn } from '@/lib/cn';
import { when } from '@/lib/format';
import { useWork } from './context';

const EMAIL_RE = /^[^\s@,]+@[^\s@,]+\.[^\s@,]+$/;

export function EmailDrawer({ open, onOpenChange, title, draft, send, sendLabel = 'Send email' }: { open: boolean; onOpenChange: (o: boolean) => void; title: string; draft: EmailDraft; send: (d: EmailDraft) => Promise<boolean>; sendLabel?: string }) {
  const [d, setD] = useState(draft);
  const [tried, setTried] = useState(false);
  const [busy, setBusy] = useState(false);
  useEffect(() => { if (open) { setD(draft); setTried(false); } }, [open, draft]);
  const toBad = !EMAIL_RE.test(d.to.trim());
  const ccBad = !!d.cc.trim() && d.cc.split(/[;,]/).some((x) => x.trim() && !EMAIL_RE.test(x.trim()));
  const go = async () => {
    setTried(true);
    if (toBad || ccBad || !d.subject.trim()) return;
    setBusy(true); const ok = await send(d); setBusy(false);
    if (ok) onOpenChange(false);
  };
  return (
    <Drawer open={open} onOpenChange={onOpenChange} title={title} description="Check the email. You can change any part before it is sent from the trade mailbox."
      footer={<><Button onClick={() => onOpenChange(false)}>Cancel</Button><Button variant="primary" icon="send" busy={busy} onClick={go}>{sendLabel}</Button></>}>
      <div className="space-y-4">
        <Field label="To" error={tried && toBad ? 'Enter one valid email address.' : undefined}>{(id, x) => <Input id={id} aria-describedby={x} invalid={tried && toBad} value={d.to} onChange={(e) => setD({ ...d, to: e.target.value })} />}</Field>
        <Field label="Copy to" hint="Separate addresses with commas." error={tried && ccBad ? 'One of these addresses is not valid.' : undefined}>{(id, x) => <Input id={id} aria-describedby={x} invalid={tried && ccBad} value={d.cc} onChange={(e) => setD({ ...d, cc: e.target.value })} />}</Field>
        <Field label="Subject" error={tried && !d.subject.trim() ? 'Enter a subject.' : undefined}>{(id) => <Input id={id} value={d.subject} onChange={(e) => setD({ ...d, subject: e.target.value })} />}</Field>
        <Field label="Message">{(id) => <Textarea id={id} rows={10} value={d.body} onChange={(e) => setD({ ...d, body: e.target.value })} />}</Field>
        {d.attachments.length > 0 && (
          <div>
            <div className="mb-1.5 text-sm font-medium text-ink-800">Attachments</div>
            <ul className="space-y-1.5">{d.attachments.map((a) => <li key={a} className="flex items-center gap-2 rounded-md border border-line bg-surface-2 px-3 py-2 text-sm"><Icon name="file" className="text-ink-500" />{a}</li>)}</ul>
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
  empty?: { text: string; hint: string };
}

/** One extracted field: value, confidence, not found state, how it was read, and the user's actions. */
export function FieldRow({ doc, f, editable, required, display = (v) => v, editor, extra, empty }: RowProps) {
  const { th, act, busy } = useWork();
  const [edit, setEdit] = useState<string | null>(null);
  const label = fieldLabel(doc, f.key);
  const save = async () => {
    if (edit == null) return;
    const v = edit.trim();
    if (v && v !== f.value) await act({ type: 'editField', doc, key: f.key, value: v }, `${label} changed`, { undo: { type: 'revertField', doc, key: f.key } });
    setEdit(null);
  };
  const diffOpen = f.bodyValue != null && !f.checked;
  return (
    <li className={cn('grid grid-cols-[minmax(0,1fr)_auto] items-start gap-x-3 gap-y-1 border-b border-line px-5 py-3 last:border-b-0 sm:grid-cols-[11rem_minmax(0,1fr)_auto]', !f.checked && 'bg-warn-soft/40')}>
      <div className="text-sm text-ink-600 max-sm:col-span-2">{label}{required && <span className="text-ink-500"> (required)</span>}</div>
      {edit != null ? (
        <div className="flex min-w-0 flex-wrap gap-2 max-sm:col-span-2">
          <div className="min-w-0 flex-1 basis-48">
            {editor ? editor(edit, setEdit) : <Input autoFocus aria-label={`Value for ${label}`} value={edit} onChange={(e) => setEdit(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') void save(); if (e.key === 'Escape') setEdit(null); }} />}
          </div>
          <Button size="sm" variant="primary" busy={busy} disabled={!edit.trim()} onClick={() => void save()}>Save</Button>
          <Button size="sm" variant="ghost" onClick={() => setEdit(null)}>Cancel</Button>
        </div>
      ) : (
        <div className="min-w-0">
          {f.value ? <div className="break-words text-base font-medium text-ink-950">{display(f.value)}</div>
            : <StateText tone={required ? 'bad' : 'warn'}>{empty?.text ?? `Not found in the ${DOC_NAME[doc]}`}</StateText>}
          <div className="mt-1 flex flex-wrap items-center gap-1.5">
            {f.manual && <Badge tone="info" icon="edit">Entered by hand</Badge>}
            {f.worked && <Badge tone="warn">Worked out, not read</Badge>}
          </div>
          {f.worked && f.raw && <div className="mt-0.5 text-sm text-ink-600">Worked out from &quot;{f.raw}&quot; in the {DOC_NAME[doc]}. Check the date.</div>}
          {f.edited && <div className="mt-0.5 text-sm text-ink-500">Changed from <span className="line-through">{f.original ? display(f.original) : 'empty'}</span>{f.editedBy && <> by {f.editedBy}{f.editedAt && <>, {when(f.editedAt)}</>}</>}</div>}
          {f.manual && !f.edited && f.editedBy && <div className="mt-0.5 text-sm text-ink-500">Typed by {f.editedBy}{f.editedAt && <>, {when(f.editedAt)}</>}</div>}
          {f.raw && !f.worked && !f.edited && doc !== 'tc' && <div className="mt-0.5 text-sm text-ink-500">Read as: {f.raw}</div>}
          {f.raw && !f.worked && !f.edited && doc === 'tc' && f.key !== 'commodityMaster' && <div className="mt-0.5 text-sm text-ink-500">Read as: {f.raw}</div>}
          {!f.value && !f.manual && <div className="mt-0.5 text-sm text-ink-600">{empty ? empty.hint : required ? 'Type it from the original document. You cannot confirm without it.' : editable ? 'Type it if the document gives it, or confirm that it is not there.' : 'The document does not give it.'}</div>}
          {f.bodyValue != null && (diffOpen ? (
            <div className="mt-2 rounded-md border border-warn-line bg-warn-soft px-3 py-2 text-sm text-ink-800">
              <div>The email body and the PDF differ. PDF: <strong>{display(f.original)}</strong>. Email body: <strong>{display(f.bodyValue)}</strong>.</div>
              <div className="mt-0.5">The PDF value is used until you pick one.</div>
              {editable && <div className="mt-2 flex flex-wrap gap-2">
                <Button size="sm" onClick={() => act({ type: 'pickValue', doc, key: f.key, from: 'pdf' }, `PDF value used for ${label}`)}>Use the PDF value</Button>
                <Button size="sm" onClick={() => act({ type: 'pickValue', doc, key: f.key, from: 'body' }, `Email body value used for ${label}`)}>Use the email body value</Button>
              </div>}
            </div>
          ) : <div className="mt-0.5 text-sm text-ink-500">The email body said {display(f.bodyValue)}. The PDF said {display(f.original)}. {f.value === f.bodyValue ? 'The email body value is used.' : 'The PDF value is used.'}</div>)}
          {extra}
        </div>
      )}
      <div className={cn('flex flex-wrap items-center justify-end gap-1.5 justify-self-end', !f.value && edit == null && 'max-sm:col-span-2 max-sm:justify-self-start')}>
        {f.found && <Confidence value={f.confidence} thresholds={th} />}
        {editable && edit == null && (<>
          {f.edited || f.manual ? <IconButton size="sm" icon="undo" label={`Undo change to ${label}`} onClick={() => act({ type: 'revertField', doc, key: f.key }, `${label} restored`)} />
            : <IconButton size="sm" icon="edit" label={f.value ? `Edit ${label}` : `Type ${label}`} onClick={() => setEdit(f.value)} />}
          {f.checked ? <span className="inline-flex h-8 items-center gap-1 px-2 text-sm font-medium text-ok"><Icon name="check" />Checked</span>
            : !diffOpen && (f.value || !required) && <Button size="sm" variant="ok" icon="check" onClick={() => act({ type: 'checkField', doc, key: f.key })}>{f.value ? 'Check' : 'Not in the document'}</Button>}
        </>)}
        {!editable && f.checked && <span className="inline-flex h-8 items-center gap-1 px-2 text-sm font-medium text-ok"><Icon name="check" />Checked</span>}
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
  const open = fields.filter((f) => !f.checked);
  const notFound = fields.filter((f) => !f.value).length;
  const list = show === 'open' ? open : fields;
  const groups = [...new Set([...(order ?? []), ...fields.map((f) => f.group)])].filter((g) => fields.some((f) => f.group === g));
  return (
    <Card>
      <CardHeader level={3} title={title} meta={meta ?? <>{fields.length - open.length} of {fields.length} checked{notFound > 0 && <>, {notFound} not found</>}</>}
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

/** A revised TC or contract is waiting next to the current one (Q1, Q5). Accepting reopens the step. */
export function RevisionBanner({ kind }: { kind: 'tc' | 'contract' }) {
  const { t, act, confirm, canEdit } = useWork();
  const mails = useMails().data ?? [];
  const r = t.pendingRevision;
  if (!r || r.kind !== kind) return null;
  const mail = mails.find((m) => m.id === r.mailId);
  const what = kind === 'tc' ? 'TC' : 'contract';
  const step = kind === 'tc' ? 1 : 2;
  return (
    <div className="mb-5">
      <Callout tone="warn" title={`A revised ${what} arrived on ${when(r.receivedAt)}`}
        action={canEdit && <div className="flex flex-wrap gap-2">
          <Button onClick={() => confirm({ title: `Ignore the revised ${what}?`, body: `The current ${what} stays as it is. The revised one is kept in the mailbox.`, confirm: 'Ignore it', reasonLabel: 'Why are you ignoring it?' }, (reason) => act({ type: 'decideRevision', accept: false, reason }, `Revised ${what} ignored`))}>Ignore</Button>
          <Button variant="primary" onClick={() => confirm({ title: `Accept the revised ${what}?`, body: `Its values replace the current ones. Step ${step} and every later step open again and must be approved again. Nothing already sent to a bank is recalled.`, confirm: 'Accept and reopen', reasonLabel: 'Why are you accepting it?' }, (reason) => act({ type: 'decideRevision', accept: true, reason }, `Revised ${what} accepted. Step ${step} is open again.`))}>Accept the revision</Button>
        </div>}>
        <p>It is held next to the current {what} and does not replace it on its own.</p>
        {mail && <p className="mt-1 text-sm text-ink-600">Email: {mail.subject}. {mail.body.split('\n').filter(Boolean).slice(1, 2).join(' ')}</p>}
      </Callout>
    </div>
  );
}

/** The stored source document with how it was read and a button that opens the original. */
export function SourceDoc({ d, openLabel, extra }: { d: StoredDoc; openLabel: string; extra?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-2 rounded-lg border border-line bg-surface px-4 py-3">
      <span className="grid size-9 shrink-0 place-items-center rounded-md bg-surface-3 text-ink-600"><Icon name="file" /></span>
      <div className="min-w-0 flex-1">
        <div className="truncate text-base font-medium">{d.source === 'body' ? 'Terms in the email body' : d.fileName}</div>
        <div className="text-sm text-ink-600">{readMethod(d)}. Received {when(d.receivedAt)}.</div>
        {extra}
      </div>
      {d.source !== 'body' && <OpenFileButton id={d.id} label={openLabel} />}
    </div>
  );
}
