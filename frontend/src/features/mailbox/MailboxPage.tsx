// Purpose: the trade mailbox. Inbox and the emails the system sent (to finance and to banks), in a list
// with a reading pane. The system sets each email's type and proposes its trade; the user confirms
// the link, links it to another trade, picks a trade for an email that is not linked, changes the type,
// marks an email as not relevant, or uploads a file by hand. Nothing is ever deleted.
// Scope: BRD S1-W01, S1-A01, S2-W02, S2-A01, S3-W01, S3-W04, S3-W08, S3-W09, S3-A01, S3-A06, P-M11, P-M13,
// P-M18, P-M19; defaults Q1, Q3, Q-S1-A01-1, Q-S3-A06-1, Q-S3-F01-1, Q-S3-F01-2, Q-P-M11-1, Q-P-M13-1.
import { useMemo, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router';
import { useAccess, useMailbox, useMails, useMasters, useProcessMails, useSyncMailbox, useTrades, useUpdateMail, useUpload } from '@/api';
import type { MailPatch } from '@/api/contract';
import { byRef, mayChangeMail, STEP_NAMES } from '@/api/domain';
import type { DocumentKind, Mail, MailType, Masters, Thresholds, Trade } from '@/api/types';
import { PageHeader } from '@/components/layout/AppShell';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Badge, Callout, Confidence, Empty, ErrorState, PageSkeleton } from '@/components/ui/display';
import { FileButton, OpenFile } from '@/components/ui/files';
import { Field, Input, Segmented, Select } from '@/components/ui/form';
import { Icon } from '@/components/ui/Icon';
import { Dialog } from '@/components/ui/overlay';
import { Tabs } from '@/components/ui/Tabs';
import { notify, notifyError } from '@/components/ui/toast';
import { Toolbar } from '@/features/admin/shared';
import { tcText, tradeText } from '@/features/trades/TradeRef';
import { cn } from '@/lib/cn';
import { plural, when } from '@/lib/format';

export const MAIL_TYPE: Record<MailType, string> = {
  plan: 'LC plan', tc: 'Trade confirmation', sc: 'Sales contract', vn: 'Vessel nomination', q88: 'Q88', vu: 'Vessel update', quote: 'Funding quote', lc: 'LC issued', other: 'Not identified',
};
const TYPE_ORDER: MailType[] = ['plan', 'tc', 'sc', 'vn', 'q88', 'vu', 'quote', 'lc', 'other'];
const UPLOAD_KINDS: { value: DocumentKind; label: string }[] = [
  { value: 'sales_contract', label: 'Sales contract' }, { value: 'trade_confirmation', label: 'Trade confirmation' }, { value: 'vessel_nomination', label: 'Vessel nomination' },
  { value: 'q88', label: 'Q88' }, { value: 'vessel_update', label: 'Vessel update' }, { value: 'lc_plan', label: 'LC plan' },
];

/** An email of the system the mail server refused. `kind` then holds the reason in words. */
const failedSend = (m: Mail) => m.box === 'out' && /^failed/i.test(m.kind ?? '');
/** An LC plan holds the LCs of many trades, so it belongs to no single trade and never waits for a link. */
const unlinked = (m: Mail) => m.box === 'in' && m.linkState === 'none' && m.type !== 'plan' && !m.notRelevant;
/** When the system last checked the mailbox: a time of day, a full date and time, or not yet. */
const checkedText = (s: string | null) => (!s ? 'Not checked yet.' : /^\d{1,2}:\d{2}$/.test(s) ? `Last checked at ${s}.` : `Last checked ${when(s)}.`);
/** When an email arrived, as a number for sorting newest first. */
const sentAt = (m: Mail) => Date.parse(m.time.replace(',', '')) || 0;
const sameText = (a: string, b: string) => a.trim().toLowerCase() === b.replace(/^To: /, '').trim().toLowerCase();
const has = (text: string, part?: string | null) => !!part && text.toLowerCase().includes(part.toLowerCase());

/** A file a user uploaded, not an email. */
const byHand = (m: Mail) => m.id.startsWith('up-');

/** Why the system proposed this trade, in words the user can check. */
function linkReason(m: Mail, t: Trade | undefined, masters: Masters): string {
  if (!t) return 'linked by the system';
  const text = `${m.subject} ${m.body}`;
  const vessel = masters.vessels.find((v) => v.imo === t.vessel)?.name ?? t.vessel;
  if (has(m.subject, t.tc)) return `subject matches TC ${t.tc}`;
  if (has(m.subject, t.contractNo)) return `subject matches contract ${t.contractNo}`;
  if (t.contractNo && has(text, t.contractNo.split('/').pop())) return `the email gives contract reference ${t.contractNo}`;
  if (has(text, t.tc)) return `the email gives TC ${t.tc}`;
  if (vessel && has(text, vessel.replace(/^M[TV]\s+/i, ''))) return `the email names vessel ${vessel}, which is on this trade only`;
  if (m.type === 'quote') return 'the email answers the quote request of this trade';
  if (m.type === 'vu' || m.type === 'vn' || m.type === 'q88') return 'the vessel name matches the vessel on this trade';
  return 'linked by the system';
}

function Row({ m, tc, active, picked, canPick, onOpen, onPick }: { m: Mail; tc?: string; active: boolean; picked: boolean; canPick: boolean; onOpen: () => void; onPick: (v: boolean) => void }) {
  return (
    <li className={cn('relative flex gap-3 border-b border-line px-4 py-3 last:border-b-0', active ? 'bg-brand-50' : 'hover:bg-surface-2', m.notRelevant && 'opacity-70')}>
      <div className="pt-0.5" onClick={(e) => e.stopPropagation()}>
        {canPick && m.box === 'in' && m.state === 'new' ? <input type="checkbox" className="size-4 accent-brand-600" checked={picked} onChange={(e) => onPick(e.target.checked)} aria-label={`Select email from ${m.name}`} /> : <span className="block size-4" />}
      </div>
      <button type="button" onClick={onOpen} aria-current={active || undefined} className="min-w-0 flex-1 text-left after:absolute after:inset-0">
        <span className="flex items-baseline gap-2">
          {m.unread && <span className="size-1.5 shrink-0 self-center rounded-full bg-brand-600" title="New email" />}
          <span className={cn('min-w-0 flex-1 truncate text-base', m.unread ? 'font-semibold text-ink-950' : 'text-ink-800')}>{m.name}</span>
          <span className="shrink-0 text-xs text-ink-500">{when(m.time)}</span>
        </span>
        <span className={cn('mt-0.5 block truncate text-sm', m.unread ? 'text-ink-950' : 'text-ink-600')}>{m.subject}</span>
        <span className="mt-1 flex items-center gap-2 text-sm text-ink-500">
          <span className="min-w-0 truncate">{[MAIL_TYPE[m.type], !m.notRelevant && m.trade && `${m.linkState !== 'auto' ? `${m.trade}, ` : ''}${tc ?? ''}`.replace(/, $/, ''), m.files.length > 1 && `${m.files.length} files`, m.duplicateOf && 'copy of an earlier email', m.notEnglish && 'not in English'].filter(Boolean).join(', ')}</span>
          {m.notRelevant ? <Badge tone="neutral">Not relevant</Badge>
            : failedSend(m) ? <Badge tone="bad">Not sent</Badge>
            : m.box === 'in' && (m.trade ? m.linkState === 'auto' && <Badge tone="info">Proposed {m.trade}</Badge> : m.type !== 'plan' && <Badge tone="warn">Not linked</Badge>)}
        </span>
      </button>
    </li>
  );
}

/** Rows drawn at once. A box can hold 1,000 emails; the search and filters always look at all of them. */
const PAGE = 100;

/** The link panel: proposed, confirmed, or not linked with the candidate trades (Q3, Q-S3-A06-1, Q-S3-F01-1). */
function LinkPanel({ m, trades, masters, canEdit }: { m: Mail; trades: Trade[]; masters: Masters; canEdit: boolean }) {
  const upd = useUpdateMail();
  const navigate = useNavigate();
  const { me } = useAccess('lc_plan');
  const [choosing, setChoosing] = useState(false);
  const [pick, setPick] = useState('');
  const trade = trades.find((t) => t.id === m.trade);
  const sup = (t: Trade) => byRef(masters.suppliers, t.supplier)?.short ?? '';
  const describe = (t: Trade) => [tradeText(t), sup(t) || t.supplier, t.contractNo && `contract ${t.contractNo}`].filter(Boolean).join(', ');
  const send = (patch: MailPatch, done: string) => upd.mutate([m.id, patch], { onSuccess: () => { notify(done); setChoosing(false); setPick(''); }, onError: notifyError });
  const chooser = (
    <div className="mt-3 flex flex-wrap items-end gap-2">
      <div className="min-w-0 flex-1 basis-60"><Select label="Trade to link" value={pick} onChange={setPick} placeholder="Choose a trade" options={trades.filter((t) => t.id !== m.trade).map((t) => ({ value: t.id, label: describe(t) }))} /></div>
      <Button variant="ghost" onClick={() => setChoosing(false)}>Cancel</Button>
      <Button variant="primary" icon="link" disabled={!pick} busy={upd.isPending} onClick={() => send({ trade: pick }, `Linked to ${pick}`)}>Link</Button>
    </div>
  );
  if (m.box === 'out') return null;
  const what = byHand(m) ? 'file' : 'email';
  if (m.notRelevant) return (
    <Callout tone="neutral" title="Marked as not relevant" action={canEdit && <Button size="sm" busy={upd.isPending} onClick={() => send({ notRelevant: false }, 'Marked as relevant')}>Mark as relevant</Button>}>
      The {what} is kept. It is not linked to any trade and is not counted as not linked.
    </Callout>
  );
  if (m.type === 'plan' && !trade) return (
    <Callout tone="info" icon="calendar" title="This is an LC plan" action={me && me.access.lc_plan !== 'none' && <Button size="sm" onClick={() => void navigate('/plan')}>Open LC plan</Button>}>
      It holds the LCs of many trades, so it is not linked to one trade.
    </Callout>
  );
  if (m.linkState === 'none' || !trade) {
    const cands = (m.candidates ?? []).map((id) => trades.find((t) => t.id === id)).filter(Boolean) as Trade[];
    return (
      <Callout tone="warn" title={canEdit ? 'Not linked. Choose a trade.' : 'Not linked to a trade'}>
        {(m.unlinkedReason || cands.length < 2) && <p>{m.unlinkedReason ?? `The system did not find the trade for this ${what}.`}</p>}
        {cands.length > 1 && <p className={m.unlinkedReason ? 'mt-1' : undefined}>This {what} can belong to {cands.length} trades.</p>}
        {m.type === 'other' && <p className="mt-1 text-sm">Set the type first, then choose the trade.</p>}
        {canEdit && m.type !== 'other' && (<>
          {cands.length > 0 && <div className="mt-3 flex flex-wrap gap-2">{cands.map((t) => <Button key={t.id} size="sm" icon="link" busy={upd.isPending} onClick={() => send({ trade: t.id }, `Linked to ${t.id}`)}>Link to {describe(t)}</Button>)}</div>}
          {choosing ? chooser : <Button size="sm" className="mt-3" onClick={() => setChoosing(true)}>{cands.length ? 'Link to another trade' : 'Choose a trade'}</Button>}
        </>)}
      </Callout>
    );
  }
  return (
    <Callout tone={m.linkState === 'auto' ? 'info' : 'ok'} title={m.linkState === 'auto' ? `Proposed trade: ${tradeText(trade)} (${linkReason(m, trade, masters)})` : `Linked to ${tradeText(trade)}${m.step ? `, step ${m.step}, ${STEP_NAMES[m.step]}` : ''}`}>
      {m.linkState === 'auto' ? <p>Check that the {what} belongs to this trade.</p> : <p>{describe(trade)}.</p>}
      {canEdit && (choosing ? chooser : (
        <div className="mt-3 flex flex-wrap gap-2">
          <Button size="sm" onClick={() => setChoosing(true)}>Link to another trade</Button>
          {m.linkState === 'auto' && <Button size="sm" variant="primary" icon="check" busy={upd.isPending} onClick={() => send({ confirmLink: true }, `Link to ${trade.id} confirmed`)}>Confirm link</Button>}
        </div>
      ))}
    </Callout>
  );
}

function Reader({ m, earlier, onOpenMail, th, trades, masters, canEdit, onProcess, busy }: { m: Mail; earlier?: Mail; onOpenMail: (id: string) => void; th: Thresholds; trades: Trade[]; masters: Masters; canEdit: boolean; onProcess: () => void; busy: boolean }) {
  const upd = useUpdateMail();
  const what = byHand(m) ? 'file' : 'email';
  const trade = trades.find((t) => t.id === m.trade);
  return (
    <article className="flex h-full flex-col" aria-label="Email">
      <header className="border-b border-line px-5 py-4">
        <div className="flex flex-wrap items-center gap-2">
          {canEdit && m.box === 'in' ? (
            <div className="w-52"><Select label={`Change the ${what} type`} value={m.type} onChange={(v) => upd.mutate([m.id, { type: v as MailType }], { onSuccess: () => notify(`Type changed to ${MAIL_TYPE[v as MailType]}`), onError: notifyError })}
              options={TYPE_ORDER.filter((x) => x !== 'lc' || m.type === 'lc').map((x) => ({ value: x, label: MAIL_TYPE[x] }))} /></div>
          ) : <Badge tone="neutral">{MAIL_TYPE[m.type]}</Badge>}
          {m.box === 'in' && m.type !== 'other' && !byHand(m) && <><Confidence value={m.confidence} thresholds={th} /><span className="text-sm text-ink-500">Type set by the system</span></>}
        </div>
        <h2 className="mt-3 text-lg font-semibold leading-snug">{m.subject}</h2>
        <div className="mt-1 text-sm text-ink-600">{m.box === 'in' ? 'From' : 'Sent'} <span className="font-medium text-ink-800">{m.name.replace(/^To: /, '')}</span>{m.from && !sameText(m.from, m.name) && <> ({m.from})</>}, {when(m.time)}</div>
        {m.kind && !failedSend(m) && !sameText(m.kind, MAIL_TYPE[m.type]) && <div className="mt-1 text-sm text-ink-500">{m.kind}</div>}
      </header>
      <div className="flex-1 space-y-4 overflow-y-auto px-5 py-4">
        <LinkPanel m={m} trades={trades} masters={masters} canEdit={canEdit} />
        {failedSend(m) && <Callout tone="bad" title="This email was not sent">{m.kind!.replace(/^failed:?\s*/i, '') || 'The mail server gave no reason.'}</Callout>}
        {m.duplicateOf && <Callout tone="neutral" title={`Same TC number as ${trade ? tradeText(trade) : 'an earlier email'}`} action={<Button size="sm" onClick={() => onOpenMail(m.duplicateOf!)}>Open the earlier one</Button>}>This TC arrived before{earlier ? ` on ${when(earlier.time)}` : ''}. It was stored with the trade as a copy. No second trade was made.</Callout>}
        {m.notEnglish && <Callout tone="warn" title={`This ${what} is not in English`}>Only English documents are read. Open the original and type the values by hand on the trade.</Callout>}
        {m.files.length > 0 && (
          <ul aria-label="Attached files" className="divide-y divide-line border-y border-line">
            {m.files.map((f) => (
              <li key={f.fileId} className="flex flex-wrap items-center gap-3 py-3">
                <span className="grid size-9 place-items-center rounded-md bg-surface-3 text-ink-600"><Icon name="file" /></span>
                <span className="min-w-0 flex-1"><span className="block truncate text-base font-medium" title={f.file}>{f.file}</span>{f.size && <span className="block text-sm text-ink-500">{f.size}</span>}</span>
                <OpenFile id={f.fileId} label="Open file" size="sm" />
              </li>
            ))}
          </ul>
        )}
        {m.body.trim() && <div className="max-w-[70ch] whitespace-pre-wrap break-words text-base leading-relaxed text-ink-800">{m.body}</div>}
      </div>
      <footer className="flex flex-wrap items-center gap-2 border-t empty:hidden border-line bg-surface-2 px-5 py-3">
        {canEdit && m.box === 'in' && !m.notRelevant && <Button variant="ghost" busy={upd.isPending} onClick={() => upd.mutate([m.id, { notRelevant: true }], { onSuccess: () => notify('Marked as not relevant', { description: `The ${what} is kept.` }), onError: notifyError })}>Not relevant</Button>}
        <div className="ml-auto flex flex-wrap gap-2 empty:hidden">
          {canEdit && m.box === 'in' && m.state === 'new' && !m.notRelevant && <Button busy={busy} icon="check" onClick={onProcess}>Mark as processed</Button>}
          {m.trade && m.linkState !== 'none' && <Link to={`/trades/${m.trade}/${m.step ?? ''}`} className={cn('inline-flex h-9 items-center gap-2 rounded-md border px-3.5 text-base font-medium', m.linkState === 'confirmed' ? 'border-brand-600 bg-brand-600 text-white hover:bg-brand-700' : 'border-line-strong bg-surface text-ink-950 hover:bg-surface-2')}>Open {m.trade}<Icon name="arrow-right" /></Link>}
        </div>
      </footer>
    </article>
  );
}

/** Kinds that are kept even when the system cannot read the file, so any file can be chosen. */
const ANY_FILE: DocumentKind[] = ['q88', 'vessel_nomination', 'cost_statement'];

/** Manual upload of a file that did not come to the trade mailbox (D12, D13, P-M13). */
function UploadDialog({ open, onOpenChange, trades, onDone }: { open: boolean; onOpenChange: (o: boolean) => void; trades: Trade[]; onDone: (m: Mail) => void }) {
  const up = useUpload();
  // Only Treasury and Finance upload the LC plan.
  const canPlan = useAccess('go_ahead').canEdit;
  const [kind, setKind] = useState<DocumentKind>('sales_contract');
  const [trade, setTrade] = useState('none');
  const noTrade = trade === 'none';
  return (
    <Dialog open={open} onOpenChange={onOpenChange} title="Upload a file by hand" description="Use this for a document that did not reach the trade mailbox. The system reads it in the same way as an emailed one."
      footer={<><Button onClick={() => onOpenChange(false)}>Cancel</Button>
        <FileButton variant="primary" busy={up.isPending} accept={ANY_FILE.includes(kind) ? '' : undefined} onFile={(f) => up.mutate([f, kind, noTrade ? undefined : trade], { onSuccess: (mail) => { onOpenChange(false); onDone(mail); }, onError: notifyError })}>Choose the file and upload</FileButton></>}>
      <div className="space-y-4">
        <Field label="What is the file?">{(id) => <Select id={id} value={kind} onChange={(v) => setKind(v as DocumentKind)} options={UPLOAD_KINDS.filter((k) => k.value !== 'lc_plan' || canPlan)} />}</Field>
        <Field label="Trade" hint={noTrade ? (kind === 'sales_contract' ? 'With no trade, the contract starts a new contract-only trade.' : 'With no trade, the file goes to the emails that are not linked.') : undefined}>
          {(id) => <Select id={id} value={trade} onChange={setTrade} options={[{ value: 'none', label: kind === 'sales_contract' ? 'No trade yet (contract only)' : 'No trade yet' }, ...trades.map((t) => ({ value: t.id, label: `${tradeText(t)}${t.contractNo ? `, contract ${t.contractNo}` : ''}` }))]} />}
        </Field>
      </div>
    </Dialog>
  );
}

export function MailboxPage() {
  const mails = useMails();
  const box = useMailbox().data;
  const trades = useTrades();
  const masters = useMasters().data;
  const { canEdit, me } = useAccess('mailbox');
  const sync = useSyncMailbox();
  const process = useProcessMails();
  const nav = useNavigate();
  const [sp, setSp] = useSearchParams();
  const tab = sp.get('box') === 'out' ? 'out' : 'in';
  const link = sp.get('link') === 'none' ? 'none' : 'all';
  const [type, setType] = useState('all');
  const [q, setQ] = useState('');
  const [picked, setPicked] = useState<string[]>([]);
  const [upOpen, setUpOpen] = useState(false);
  const [room, setRoom] = useState(PAGE);
  const all = useMemo(() => [...(mails.data ?? [])].sort((a, b) => sentAt(b) - sentAt(a)), [mails.data]);
  if (mails.isPending || trades.isPending || !box || !masters) return <PageSkeleton />;
  if (mails.isError) return <ErrorState error={mails.error} onRetry={() => mails.refetch()} />;
  if (trades.isError) return <ErrorState error={trades.error} onRetry={() => trades.refetch()} />;
  const inTab = all.filter((m) => m.box === tab);
  const tcs = new Map(trades.data.map((t) => [t.id, tcText(t.tc)]));
  const tcOf = (m: Mail) => (m.trade ? tcs.get(m.trade) : undefined);
  const list = inTab.filter((m) => (type === 'all' || m.type === type) && (link === 'all' || unlinked(m)) && (!q || [m.subject, m.name, m.trade, tcOf(m)].join(' ').toLowerCase().includes(q.toLowerCase())));
  const openId = sp.get('id');
  const open = list.find((m) => m.id === openId) ?? all.find((m) => m.id === openId && m.box === tab) ?? list[0];
  const toProcess = all.filter((m) => m.box === 'in' && m.state === 'new' && !m.notRelevant);
  const notLinked = all.filter(unlinked).length;
  const setParam = (k: string, v: string | null) => setSp((p) => { if (v) p.set(k, v); else p.delete(k); return p; }, { replace: true, preventScrollReset: true });
  const run = (ids: string[]) => process.mutate([ids], { onSuccess: (r) => { setPicked([]); notify(`${plural(r.processed, 'email')} processed`); }, onError: notifyError });
  const types = [{ value: 'all', label: `All types (${inTab.length})` }, ...TYPE_ORDER.map((v) => ({ v, n: inTab.filter((m) => m.type === v).length })).filter((o) => o.n > 0).map((o) => ({ value: o.v as string, label: `${MAIL_TYPE[o.v]} (${o.n})` }))];

  return (
    <>
      <PageHeader title="Mailbox" description={<>{box.address ? `Emails to ${box.address}.` : 'No mailbox connected.'} The system reads each email, sets its type and proposes its trade. You confirm the link. {box.address && checkedText(box.lastSync)}</>}
        actions={<>
          <Button icon="refresh" busy={sync.isPending} onClick={() => sync.mutate([], { onSuccess: () => notify('Mailbox checked', { description: 'No new trade emails since the last check.' }), onError: notifyError })}>Check now</Button>
          {canEdit && <Button icon="upload" onClick={() => setUpOpen(true)}>Upload a file</Button>}
          {canEdit && <Button icon="check" disabled={!toProcess.length} onClick={() => run(picked.length ? picked : toProcess.map((m) => m.id))}>{picked.length ? `Process ${picked.length} selected` : toProcess.length ? `Process all ${toProcess.length}` : 'Process all'}</Button>}
        </>} />
      <Tabs label="Mailbox folders" value={tab} onChange={(v) => setSp({ box: v }, { replace: true, preventScrollReset: true })}
        tabs={[{ value: 'in', label: toProcess.length ? `Inbox, ${toProcess.length} new` : 'Inbox' }, { value: 'out', label: 'Sent by the system' }]}>
        {tab === 'out' && <p className="mb-3 text-sm text-ink-600">An email to a bank goes only after finance checks it and presses send. The emails to finance go out by themselves.</p>}
        <Card className="overflow-hidden">
          <div className={cn(sp.get('id') && 'max-lg:hidden')}><Toolbar>
            <div className="relative w-full sm:w-72"><Icon name="search" className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-ink-500" /><Input aria-label="Search emails" placeholder="Sender, subject, trade or TC" value={q} onChange={(e) => setQ(e.target.value)} className="pl-9" /></div>
            {tab === 'in' && <Segmented label="Link" value={link} onChange={(v) => setParam('link', v === 'none' ? 'none' : null)} options={[{ value: 'all', label: 'All emails' }, { value: 'none', label: 'Not linked', count: notLinked || undefined }]} />}
            <Select label="Email type" className="w-56 max-sm:w-full" value={type} onChange={setType} options={types} />
          </Toolbar></div>
          <div className="grid lg:h-[calc(100dvh-22.5rem)] lg:min-h-[28rem] lg:grid-cols-[400px_minmax(0,1fr)]">
          <div className={cn('min-h-0 overflow-y-auto border-line lg:border-r', sp.get('id') && 'max-lg:hidden')}>
            {list.length === 0 ? (
              !inTab.length && tab === 'in' ? <Empty icon="mail" title="No emails yet">{box.address ? 'Trade emails appear here after the next mailbox check.' : 'Emails appear here once an administrator connects the trade mailbox.'}{canEdit && ' You can also upload a file.'}</Empty>
                : link === 'none' && !q && type === 'all' ? <Empty icon="check" title="Every email is linked">An email the system cannot link to one trade appears here, with the trades it could belong to.</Empty>
                : tab === 'out' && !q ? <Empty icon="send" title="Nothing sent yet">Emails to finance and to banks appear here after they are sent.</Empty>
                  : <Empty icon="mail" title="No emails match">Clear the search or choose All types.</Empty>
            ) : (
              <ul aria-label={tab === 'in' ? 'Inbox' : 'Sent'}>{list.slice(0, room).map((m) => <Row key={m.id} m={m} tc={tcOf(m)} active={open?.id === m.id} picked={picked.includes(m.id)} canPick={canEdit} onOpen={() => setParam('id', m.id)} onPick={(v) => setPicked((p) => (v ? [...p, m.id] : p.filter((x) => x !== m.id)))} />)}
                {list.length > room && <li className="flex flex-wrap items-center justify-between gap-2 px-4 py-3 text-sm text-ink-600">{room} of {list.length} emails shown<Button size="sm" onClick={() => setRoom((x) => x + PAGE)}>Show more</Button></li>}
              </ul>
            )}
          </div>
          <div className={cn('min-h-0', !sp.get('id') && 'max-lg:hidden')}>
            {sp.get('id') && <button type="button" onClick={() => setParam('id', null)} className="flex items-center gap-1 px-5 pt-4 text-sm font-medium text-brand-700 lg:hidden"><Icon name="arrow-left" className="size-3.5" />All emails</button>}
            {open ? <Reader key={open.id} m={open} earlier={all.find((x) => x.id === open.duplicateOf)} onOpenMail={(id) => setSp({ box: 'in', id }, { replace: true, preventScrollReset: true })} th={box.thresholds} trades={trades.data} masters={masters} canEdit={mayChangeMail(open.type, me?.access)} busy={process.isPending} onProcess={() => run([open.id])} /> : <Empty icon="mail" title={inTab.length ? 'Choose an email to read it' : 'Emails open here'} />}
          </div>
          </div>
        </Card>
      </Tabs>
      <UploadDialog open={upOpen} onOpenChange={setUpOpen} trades={trades.data}
        onDone={(mail) => {
          notify('File uploaded', { description: mail.trade ? `It is on ${mail.trade}.` : 'It is in the emails that are not linked. Choose its trade.' });
          if (mail.type === 'sc' && mail.trade && mail.step === 2) nav(`/trades/${mail.trade}/2`); else setSp({ box: 'in', id: mail.id }, { replace: true });
        }} />
    </>
  );
}
