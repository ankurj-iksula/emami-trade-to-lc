// Purpose: the funding quotes of a trade's LC lines. Finance asks the banks from here and sends the final quote by email;
// the system reads its three parts (confirmation, interim funding, RA funding), each from its own bank. That email is
// the go-ahead itself (D41). When a value is not sure or does not fit the LC line, a person checks it first.
// While asking the banks is switched off, a request goes to finance by itself; it can be read here and sent again.
// Roles: rates show only to users who may view financing. Treasury and Finance change quotes and give the go-ahead;
// the others can ask for it. Trade, Treasury and Finance can move an approved quote to another LC line (D42).
// Scope: decisions D34, D35, D41, D42.
import { useState } from 'react';
import { useNavigate } from 'react-router';
import { useAccess } from '@/api';
import type { FundingQuote, PartKey, PlanLine, QuoteRequest } from '@/api/types';
import { Button } from '@/components/ui/Button';
import { Card, CardFooter, CardHeader } from '@/components/ui/Card';
import { Callout, Confidence, StateText } from '@/components/ui/display';
import { Drawer } from '@/components/ui/overlay';
import { Table, TBody, Td, Th, THead, Tr } from '@/components/ui/table';
import { bankName, lineState, PARTS, qtyText } from '@/features/plan/shared';
import { cn } from '@/lib/cn';
import { plural, when } from '@/lib/format';
import { useLookups, useWork } from '../context';
import { AskBanks, canAskFor, CompareReplies } from './BankAsks';
import { MoveQuote } from './MoveQuote';
import { QuoteDrawer } from './QuoteDrawer';

function Part({ q, k }: { q: FundingQuote | null; k: PartKey }) {
  const { th } = useWork();
  const p = q?.[k];
  if (!p) return <span className="text-ink-500">{q ? 'Not used' : 'No quote yet'}</span>;
  return (
    <div><div className="max-w-48 font-medium">{p.rate ?? <span className="font-normal text-ink-500">Rate hidden</span>}</div>
      <div className="flex flex-wrap items-center gap-1.5 text-sm text-ink-600">{p.bank}{q?.toCheck.includes(k) && p.confidence != null && <Confidence value={p.confidence} thresholds={th} />}</div></div>
  );
}

/** The state of the go-ahead in words. */
function GoAhead({ l }: { l: PlanLine }) {
  const q = l.quote;
  if (q?.goAhead) return <div><StateText tone="ok">{q.goAhead.byEmail ? 'Given by email' : 'Given'}</StateText><div className="text-sm text-ink-500">{q.goAhead.by}, {when(q.goAhead.at)}</div></div>;
  if (q) return <StateText tone="warn">{q.toCheck.length ? `${plural(q.toCheck.length, 'value')} to check` : 'Not given yet'}</StateText>;
  const [tone, text] = lineState(l);
  return <StateText tone={tone}>{text}</StateText>;
}

/** Until when the quote is valid. A quote without an end date stays valid. */
function Until({ l }: { l: PlanLine }) {
  const q = l.quote;
  if (!q) return <span className="text-ink-500">No quote yet</span>;
  const check = q.toCheck.includes('validUntil');
  return (
    <div>{q.validUntil ? when(q.validUntil) : 'No end date'}
      {q.validUntil && !l.locked && (q.expired ? <div className="text-sm text-bad">Ended</div> : q.endsBeforeLcDate && <div className="text-sm text-bad">Before the LC date</div>)}
      {check && !l.locked && <div className="text-sm text-warn">To check</div>}</div>
  );
}

type Panel = { kind: 'quote' | 'compare' | 'move'; line: string } | { kind: 'request' | 'ask' };

export function QuoteCard({ lines }: { lines: PlanLine[] }) {
  const { t, m, act, confirm, busy, canEdit, me } = useWork();
  const { bank } = useLookups();
  const nav = useNavigate();
  const finView = useAccess('financing').canView;
  const canGo = useAccess('go_ahead').canEdit;
  const canMove = useAccess('lc_plan').canEdit;
  const [panel, setPanel] = useState<Panel | null>(null);
  const closed = () => setPanel(null);
  const asking = t.bankAsks.on;
  // The request to finance exists only while the system does not ask the banks itself.
  const req = asking ? null : t.quoteRequest;
  const askable = asking && canGo ? lines.filter((l) => canAskFor(l, t.bankAsks.texts)) : [];
  const waiting = lines.filter((l) => l.quote && !l.quote.goAhead && !l.locked);
  const asksOf = (l: PlanLine) => t.bankAsks.asks.filter((a) => a.line === l.id);
  // The Trade and Import and export teams, and finance itself, may ask finance for the go-ahead.
  const canAsk = me?.access.lc === 'edit';

  const goAll = () => {
    const stop = waiting.find((l) => l.quote && (l.quote.toCheck.length || l.quote.endsBeforeLcDate || l.quote.expired));
    // The quote that needs attention opens, with the reason in it.
    if (stop) { setPanel({ kind: 'quote', line: stop.id }); return; }
    confirm({ title: 'Give the go-ahead', body: `The LC ${waiting.length > 1 ? 'applications' : 'application'} of ${waiting.map((l) => `${l.name}, ${bankName(m, l, true)}`).join('; ')} will use ${waiting.length > 1 ? 'these quotes' : 'this quote'}.`, confirm: 'Give go-ahead', icon: 'check' },
      () => act({ type: 'giveGoAhead', lines: waiting.map((l) => l.id) }, `Go-ahead given for ${plural(waiting.length, 'LC')}`));
  };
  const newer = lines.filter((l) => l.quote?.newerMailId);
  const doubtful = lines.filter((l) => l.quote && !l.quote.goAhead && !l.locked && l.quote.doubts.length > 0);
  const notes = !!req?.problem || newer.length > 0 || doubtful.length > 0;
  const meta = !finView || asking ? undefined : req?.sentAt ? `Quote request sent to finance on ${when(req.sentAt)}` : req?.problem ? 'The quote request was not sent' : req ? 'The quote request is on its way to finance'
    : lines.some((l) => l.state === 'missing') ? 'The request goes to finance when every detail is known' : undefined;
  return (
    <>
      <Card>
        <CardHeader level={3} title="Funding quote" meta={meta} actions={req ? <Button size="sm" icon="eye" onClick={() => setPanel({ kind: 'request' })}>View request</Button>
          : askable.length > 0 && <Button size="sm" variant={!waiting.length && askable.some((l) => !l.quote && !asksOf(l).length) ? 'primary' : 'secondary'} icon="send" onClick={() => setPanel({ kind: 'ask' })}>Ask banks</Button>} />
        {notes && (
          <div className="space-y-3 px-5 pt-4">
            {req?.problem && <Callout tone="bad" title="The quote request did not go to finance" action={canEdit && !!req.to && <Button size="sm" icon="send" busy={busy} onClick={() => act({ type: 'sendQuoteRequest' }, 'The quote request is sent to finance again')}>Send again</Button>}>{req.problem}</Callout>}
            {newer.map((l) => (
              <Callout key={l.id} tone="warn" title={`Finance sent a newer quote for ${l.name}`} action={<Button size="sm" icon="mail" onClick={() => nav(`/mailbox?id=${l.quote?.newerMailId}`)}>Open the email</Button>}>
                The quote below is kept, because {l.quote?.goAhead ? 'finance gave the go-ahead for it. To use the new values, take back the go-ahead and change the quote.' : 'a person typed it. To use the new values, change the quote.'}
              </Callout>))}
            {doubtful.map((l) => (
              <Callout key={l.id} tone="warn" title={`Please check the quote of ${l.name}`} action={canEdit && <Button size="sm" onClick={() => setPanel({ kind: 'quote', line: l.id })}>Check quote</Button>}>{l.quote?.doubts.join(' ')}</Callout>))}
          </div>)}
        <div className={cn(notes && 'mt-4 border-t border-line')}>
          <Table label="Funding quote">
            <THead><Th>LC bank</Th>{PARTS.map(([k, n]) => <Th key={k}>{n}</Th>)}<Th>Valid until</Th><Th>Finance go-ahead</Th><Th><span className="sr-only">Actions</span></Th></THead>
            <TBody>{lines.map((l) => {
              const q = l.quote, asks = asksOf(l), replies = asks.filter((a) => a.reply);
              const open = canEdit && !l.locked && !q?.goAhead;
              return (
                <Tr key={l.id}>
                  <Td label="LC bank" strong><div>{bankName(m, l, true)}<div className="text-sm font-normal text-ink-500"><span className="whitespace-nowrap">{l.name},</span> <span className="whitespace-nowrap">{qtyText(l.qty)}</span></div></div></Td>
                  {PARTS.map(([k, n]) => <Td key={k} label={n}><Part q={q} k={k} /></Td>)}
                  <Td label="Valid until" className="whitespace-nowrap"><Until l={l} /></Td>
                  <Td label="Go-ahead"><div><GoAhead l={l} />{asks.length > 0 && <div className="mt-1 text-sm text-ink-500">Asked: {[...new Set(asks.map((a) => bank(a.bank).short))].join(', ')}</div>}{asks.filter((a) => a.state === 'failed').map((a) => <div key={a.id} className="text-sm text-bad">The email to {bank(a.bank).short} was not sent. {a.failure}</div>)}</div></Td>
                  <Td className="text-right">{(finView || (canMove && q?.goAhead && !l.locked)) && <div className="flex flex-wrap gap-2 md:justify-end">
                    {asking && open && replies.length > 0 && <Button size="sm" onClick={() => setPanel({ kind: 'compare', line: l.id })}>{replies.length === 1 ? 'View 1 reply' : `Compare ${replies.length} replies`}</Button>}
                    {finView && (q || open) && <Button size="sm" icon={!open ? 'eye' : q ? 'check' : 'edit'} aria-label={`${!open ? 'View quote' : q ? 'Check quote' : 'Enter quote'} for ${l.name}`} onClick={() => setPanel({ kind: 'quote', line: l.id })}>{!open ? 'View' : q ? 'Check quote' : 'Enter quote'}</Button>}
                    {canMove && q?.goAhead && !l.locked && <Button size="sm" aria-label={`Move the quote of ${l.name}`} onClick={() => setPanel({ kind: 'move', line: l.id })}>Move quote</Button>}
                  </div>}</Td>
                </Tr>);
            })}</TBody>
          </Table>
        </div>
        <CardFooter>
          <span className="min-w-60 flex-1 text-sm text-ink-600">{asking ? 'Finance checks each email before it goes to a bank. ' : ''}The final quote email of finance is read into this table and is the go-ahead. A bank reply needs the choice and the go-ahead of finance.</span>
          {waiting.length > 0 && (canGo ? <Button variant="primary" icon="check" busy={busy} onClick={goAll}>{waiting.length === 1 ? 'Give go-ahead for 1 LC' : `Give go-ahead for ${waiting.length} LCs`}</Button>
            : canAsk && <Button icon="send" busy={busy} onClick={() => confirm({ title: 'Ask finance for the go-ahead?', body: `Finance gets an email that asks for the go-ahead of ${waiting.map((l) => l.name).join(', ')}.`, confirm: 'Send to finance', icon: 'send' }, () => act({ type: 'askGoAhead' }, 'Finance is asked for the go-ahead'))}>Ask finance for the go-ahead</Button>)}
        </CardFooter>
      </Card>
      {panel?.kind === 'request' && req && <RequestDrawer r={req} lines={lines} onClose={closed} />}
      {panel?.kind === 'ask' && <AskBanks lines={lines} onClose={closed} />}
      {panel && 'line' in panel && lines.filter((l) => l.id === panel.line).map((l) => (
        panel.kind === 'quote' ? <QuoteDrawer key={l.id} l={l} onClose={closed} /> : panel.kind === 'move' ? <MoveQuote key={l.id} l={l} onClose={closed} /> : <CompareReplies key={l.id} l={l} asks={asksOf(l)} onClose={closed} />))}
    </>
  );
}

function RequestDrawer({ r, lines, onClose }: { r: QuoteRequest; lines: PlanLine[]; onClose: () => void }) {
  const { act, busy, canEdit } = useWork();
  const [open, setOpen] = useState(true);
  const close = () => { setOpen(false); setTimeout(onClose, 300); };
  const names = lines.filter((l) => r.lines.includes(l.id)).map((l) => l.name).join(', ');
  // The server sends the request again only for lines that still wait for a quote.
  const again = canEdit && !!r.sentAt && lines.some((l) => l.state === 'quote');
  return (
    <Drawer open={open} onOpenChange={(o) => { if (!o) close(); }} title="Quote request to finance" description="The system made this email from the LC plan and the trade. It goes to finance only, not to any bank."
      footer={<><Button onClick={close}>Close</Button>{again && <Button icon="send" busy={busy} onClick={async () => { if (await act({ type: 'sendQuoteRequest' }, 'The quote request is sent to finance again')) close(); }}>Send again</Button>}</>}>
      <dl className="grid grid-cols-[6rem_minmax(0,1fr)] gap-y-1.5 text-base">
        <dt className="text-ink-500">To</dt><dd className="break-words">{r.to || 'No finance email address is set'}</dd>
        <dt className="text-ink-500">Subject</dt><dd>{r.subject}</dd>
        {names && <><dt className="text-ink-500">LC lines</dt><dd>{names}</dd></>}
        <dt className="text-ink-500">Sent</dt><dd>{r.sentAt ? when(r.sentAt) : 'Not sent yet'}</dd>
      </dl>
      {r.problem && <div className="mt-4"><Callout tone="bad" title="The email was not sent">{r.problem}</Callout></div>}
      <div className="mt-4 whitespace-pre-wrap break-words rounded-md border border-line bg-surface-2 px-4 py-3 text-base">{r.body}</div>
    </Drawer>
  );
}
