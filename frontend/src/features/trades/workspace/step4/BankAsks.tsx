// Purpose: quotes asked from banks through the app, the normal way (D35). Finance chooses the LC lines, the banks and
// the parts to ask for, then reads and sends one email for each bank. The replies stand side by side, and finance
// chooses one for each part. A bank reply is never the go-ahead.
// Rule: nothing goes to a bank before the user presses send (D17). An administrator can switch this off; the system
// then asks finance by email instead.
import { useMemo, useState } from 'react';
import { useNavigate } from 'react-router';
import { useCompany } from '@/api';
import type { BankAsk, EmailDraft, PartKey, PlanLine } from '@/api/types';
import { Button } from '@/components/ui/Button';
import { Callout } from '@/components/ui/display';
import { Checkbox } from '@/components/ui/form';
import { Drawer, FooterError } from '@/components/ui/overlay';
import { andList, bankName, lineState, PARTS, qtyText } from '@/features/plan/shared';
import { when } from '@/lib/format';
import { useLookups, useWork } from '../context';
import { EmailDrawer } from '../shared';

/** An LC line finance can ask a bank about: its details are known and no quote is approved yet. */
export const canAskFor = (l: PlanLine, texts: Record<string, string>) => !!texts[l.id] && !l.locked && !l.quote?.goAhead && l.state !== 'missing';

export function AskBanks({ lines, onClose }: { lines: PlanLine[]; onClose: () => void }) {
  const { t, m, act } = useWork();
  const { bank: bankOf } = useLookups();
  const { texts, banks, asks } = t.bankAsks;
  const copyTo = useCompany().data?.rfqCc ?? '';
  const [open, setOpen] = useState(true);
  const ready = lines.filter((l) => canAskFor(l, texts));
  // The lines that still have no quote are chosen at the start.
  const [picked, setPicked] = useState<string[]>(() => { const none = ready.filter((l) => !l.quote); return (none.length ? none : ready).map((l) => l.id); });
  const [parts, setParts] = useState<Record<string, PartKey[]>>({});
  const [queue, setQueue] = useState<string[]>([]);
  const [at, setAt] = useState(0);
  const [tried, setTried] = useState(false);
  const close = () => { setOpen(false); setTimeout(onClose, 300); };
  const usable = banks.filter((b) => !b.problem), stopped = banks.filter((b) => b.problem);
  const chosen = usable.filter((b) => parts[b.bank]?.length).map((b) => b.bank);
  const mail = banks.find((b) => b.bank === queue[at]);
  const flipLine = (id: string) => setPicked((p) => (p.includes(id) ? p.filter((x) => x !== id) : [...p, id]));
  const flip = (id: string, k: PartKey) => setParts((p) => { const has = p[id] ?? []; return { ...p, [id]: has.includes(k) ? has.filter((x) => x !== k) : [...has, k] }; });

  const draft = useMemo<EmailDraft>(() => {
    if (!mail) return { to: '', cc: '', subject: '', body: '', attachments: [] };
    const names = andList(PARTS.filter(([k]) => parts[mail.bank]?.includes(k)).map(([, n]) => (n.startsWith('RA') ? n : n.toLowerCase())));
    const about = ready.filter((l) => picked.includes(l.id)).map((l) => texts[l.id]).join('\n\n');
    const fill = (x: string) => x.replaceAll('{lines}', about).replaceAll('{parts}', names);
    return { to: mail.to, cc: copyTo, attachments: [], subject: fill(mail.subject), body: fill(mail.body) };
    // The choices do not change while an email is open, and the text of a line only when the line changes.
  }, [mail?.bank, copyTo]);

  if (mail) return (
    <EmailDrawer key={mail.bank} open={open} onOpenChange={(o) => { if (!o) close(); }}
      title={`Quote request to ${bankOf(mail.bank).name}${queue.length > 1 ? `, ${at + 1} of ${queue.length}` : ''}`} draft={draft} note={!mail.body.includes('{lines}') && <Callout tone="warn" title="This email does not name the LC lines">{'The quote request text of this bank has no field {lines}. Type the LC lines in the message. An administrator can add the field on the page Email templates and lists.'}</Callout>} sendLabel={at + 1 < queue.length ? 'Send and check the next one' : 'Send email'}
      send={async ({ to, cc, subject, body }) => {
        const ok = await act({ type: 'askBank', lines: picked, bank: mail.bank, parts: parts[mail.bank] ?? [], email: { to, cc, subject, body } }, `Quote request sent to ${bankOf(mail.bank).name}`);
        if (ok && at + 1 < queue.length) { setAt(at + 1); return false; }
        return ok;
      }} />
  );
  const go = () => { setTried(true); if (chosen.length && picked.length) { setAt(0); setQueue(chosen); } };
  return (
    <Drawer open={open} onOpenChange={(o) => { if (!o) close(); }} title="Ask banks for a quote" description="Choose the LC lines, the banks and the parts. You check each email before it goes."
      footer={<><FooterError>{!tried ? null : !picked.length ? 'Choose at least one LC line.' : !chosen.length ? 'Tick at least one part for one bank.' : null}</FooterError><Button onClick={close}>Cancel</Button><Button variant="primary" onClick={go}>{chosen.length > 1 ? `Check the ${chosen.length} emails` : 'Check the email'}</Button></>}>
      <div className="space-y-6">
        <fieldset><legend className="text-md font-semibold">1. LC lines</legend>
          <p className="text-sm text-ink-500">One email to a bank asks for all the lines you choose.</p>
          <div className="mt-2 divide-y divide-line rounded-md border border-line">{lines.map((l) => {
            const can = ready.some((x) => x.id === l.id), asked = [...new Set(asks.filter((a) => a.line === l.id).map((a) => bankOf(a.bank).short))];
            return (
              <div key={l.id} className="px-4 py-2.5">{can
                ? <Checkbox checked={picked.includes(l.id)} onChange={() => flipLine(l.id)} label={<span><span className="font-medium">{l.name}, {bankName(m, l)}, {qtyText(l.qty)}</span>{asked.length > 0 && <span className="block text-sm text-ink-500">Asked: {asked.join(', ')}</span>}</span>} />
                : <span className="text-base text-ink-500">{l.name}, {bankName(m, l)}: {l.quote?.goAhead ? 'the quote is approved' : lineState(l)[1].toLowerCase()}</span>}</div>);
          })}</div>
        </fieldset>
        <fieldset><legend className="text-md font-semibold">2. Banks and parts</legend>
          <p className="text-sm text-ink-500">Tick what you want to ask each bank for.</p>
          {!usable.length ? <p className="mt-2 text-base text-ink-600">{banks.length ? 'No bank can be asked yet. See the reason for each bank below.' : 'The bank master has no bank yet. An administrator adds them on the page Banks and templates.'}</p> : (
            <div className="mt-2 divide-y divide-line rounded-md border border-line">{usable.map((b) => (
              <div key={b.bank} role="group" aria-label={bankOf(b.bank).name} className="px-4 py-3"><div className="font-medium">{bankOf(b.bank).name}</div>
                <div className="mt-1.5 flex flex-wrap gap-x-5 gap-y-2">{PARTS.map(([k, n]) => <Checkbox key={k} checked={!!parts[b.bank]?.includes(k)} onChange={() => flip(b.bank, k)} label={n} />)}</div>
              </div>))}</div>)}
          {stopped.length > 0 && <div className="mt-3 space-y-1 text-sm text-ink-600">{stopped.map((b) => <p key={b.bank}><span className="font-medium">{bankOf(b.bank).name}</span> cannot be asked yet. {b.problem}</p>)}</div>}
        </fieldset>
      </div>
    </Drawer>
  );
}

export function CompareReplies({ l, asks, onClose }: { l: PlanLine; asks: BankAsk[]; onClose: () => void }) {
  const { m, act, busy } = useWork();
  const { bank } = useLookups();
  const nav = useNavigate();
  const [open, setOpen] = useState(true);
  const [choice, setChoice] = useState<Partial<Record<PartKey, string>>>({});
  const [tried, setTried] = useState(false);
  const close = () => { setOpen(false); setTimeout(onClose, 300); };
  const use = async () => {
    setTried(true);
    if (!Object.keys(choice).length) return;
    if (await act({ type: 'chooseReplies', line: l.id, choices: choice }, 'The quote is filled from the bank replies', { description: 'Please check it and give the go-ahead.' })) close();
  };
  return (
    <Drawer open={open} onOpenChange={(o) => { if (!o) close(); }} title="Compare bank replies" description={`${l.name}, ${bankName(m, l)}, ${qtyText(l.qty)}`}
      footer={<><FooterError>{tried && !Object.keys(choice).length ? 'Choose at least one reply.' : null}</FooterError><Button onClick={close}>Cancel</Button><Button variant="primary" icon="check" busy={busy} onClick={use}>Use these replies</Button></>}>
      <div className="space-y-4">{PARTS.map(([k, name]) => {
        const asked = asks.filter((a) => a.parts.includes(k)), rows = asked.filter((a) => a.reply?.[k]);
        return (
          <fieldset key={k} className="rounded-md border border-line px-4 pb-3 pt-2"><legend className="px-1 text-sm font-semibold">{name}</legend>
            {!rows.length ? <p className="text-base text-ink-600">{asked.length ? 'No reply with a rate yet.' : 'No bank was asked for this part.'}</p> : rows.map((a) => (
              <div key={a.id} className="flex items-start gap-3 py-2">
                <label className="flex min-w-0 flex-1 cursor-pointer items-start gap-3">
                  <input type="radio" name={`reply-${k}`} checked={choice[k] === a.id} onChange={() => setChoice((c) => ({ ...c, [k]: a.id }))} className="mt-1 size-4 accent-brand-600" />
                  <span className="min-w-0"><span className="block font-medium">{a.reply?.[k]}</span><span className="block text-sm text-ink-600">{bank(a.bank).name}, {a.reply?.validUntil ? `valid until ${when(a.reply.validUntil)}` : 'no end date in the reply'}</span></span>
                </label>
                {a.reply?.mailId && <Button size="sm" variant="ghost" icon="mail" aria-label={`Open the email of ${bank(a.bank).name}`} onClick={() => nav(`/mailbox?id=${a.reply?.mailId}`)}>Email</Button>}
              </div>))}
            {choice[k] && <Button size="sm" variant="ghost" onClick={() => setChoice(({ [k]: _drop, ...rest }) => rest)}>Do not use this part</Button>}
          </fieldset>);
      })}
      </div>
    </Drawer>
  );
}
