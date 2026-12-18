// Purpose: the funding quote of one LC line: the bank and the rate of each part, what the rate is made of, until when the
// quote is valid, the funding code and the bank's cost statement. A value that is not sure, or an email that does not
// fit the LC line, asks for a tick that a person checked it. Finance gives or takes back the go-ahead here; the final
// quote email of finance is the go-ahead itself. With the go-ahead, or after the line is with the bank, the quote is
// read-only.
// Scope: decisions D34, D41, D43.
import { useState } from 'react';
import { useNavigate } from 'react-router';
import { useAccess, useUpload } from '@/api';
import type { PartKey, PlanLine, RateTerms } from '@/api/types';
import { Button } from '@/components/ui/Button';
import { Fact } from '@/components/ui/Card';
import { Callout, Confidence } from '@/components/ui/display';
import { FileButton, OpenFile } from '@/components/ui/files';
import { Checkbox, DateInput, Field, Input } from '@/components/ui/form';
import { Drawer, FooterError } from '@/components/ui/overlay';
import { notifyError } from '@/components/ui/toast';
import { bankName, lineValue, PARTS, qtyText } from '@/features/plan/shared';
import { cn } from '@/lib/cn';
import { plural, when } from '@/lib/format';
import { useWork } from '../context';

/** "Base 1M SOFR, margin 0.5%, minimum USD 350, for 14 days". */
const termsText = (x: RateTerms | null | undefined) => {
  // A plain rate such as 0.45% has no other terms: its one number is the rate already shown.
  const all = x && (x.base || x.minimum || x.days != null) ? [x.base && `base ${x.base}`, x.base && x.margin != null && `margin ${x.margin}%`, x.minimum && `minimum ${x.minimum}`, x.days != null && `for ${plural(x.days, 'day')}`].filter(Boolean).join(', ') : '';
  return all ? all[0].toUpperCase() + all.slice(1) : '';
};

type Values = Record<PartKey, { bank: string; rate: string; ok: boolean }>;

export function QuoteDrawer({ l, onClose }: { l: PlanLine; onClose: () => void }) {
  const { m, th, act, busy, canEdit } = useWork();
  const nav = useNavigate();
  const canGo = useAccess('go_ahead').canEdit;
  const q = l.quote;
  const edit = canEdit && !l.locked && !q?.goAhead;
  const [open, setOpen] = useState(true);
  const [v, setV] = useState<Values>(() => Object.fromEntries(PARTS.map(([k]) => [k, { bank: q?.[k]?.bank ?? '', rate: q?.[k]?.rate ?? '', ok: false }])) as Values);
  const [until, setUntil] = useState(q?.validUntil ?? '');
  const [code, setCode] = useState(q?.fundingCode ?? '');
  /** Ticks for what is no part: the end date, and that the quote belongs to this line. */
  const [okUntil, setOkUntil] = useState(false);
  const [okMatch, setOkMatch] = useState(false);
  const [error, setError] = useState('');
  const close = () => { setOpen(false); setTimeout(onClose, 300); };
  const set = (k: PartKey, p: Partial<Values[PartKey]>) => { setError(''); setV((x) => ({ ...x, [k]: { ...x[k], ...p } })); };

  const kept = (k: PartKey) => v[k].bank.trim() === (q?.[k]?.bank ?? '') && v[k].rate.trim() === (q?.[k]?.rate ?? '');
  /** Read with a low confidence, not changed by hand and not ticked yet. */
  const toTick = (k: PartKey) => !!q?.toCheck.includes(k) && kept(k);
  const checkUntil = !!q?.toCheck.includes('validUntil') && until === (q.validUntil ?? ''), checkMatch = !!q?.toCheck.includes('match');
  const dirty = !q || okUntil || okMatch || PARTS.some(([k]) => !kept(k) || v[k].ok) || until !== (q.validUntil ?? '') || code.trim() !== (q.fundingCode ?? '');

  const problem = (forGoAhead: boolean): string => {
    const half = PARTS.find(([k]) => !v[k].bank.trim() !== !v[k].rate.trim());
    if (half) return `Fill in both the bank and the rate for ${half[1]}.`;
    if (PARTS.every(([k]) => !v[k].bank.trim())) return 'Fill in at least one part of the quote.';
    if (!forGoAhead) return '';
    const tick = PARTS.find(([k]) => toTick(k) && !v[k].ok);
    if (tick) return `Check the rate of the ${tick[0] === 'ra' ? tick[1] : tick[1].toLowerCase()} with the email first, then tick it.`;
    if (checkMatch && !okMatch) return `Check that this quote is for ${l.name}, then tick it.`;
    if (checkUntil && !okUntil) return 'Check the end date with the email first, then tick it.';
    if (l.date && until && until < l.date) return `This quote ends before the LC date, ${when(l.date)}. Enter a new quote.`;
    return '';
  };
  /** Values left as they were keep their tick; a typed value counts as checked. */
  const parts = () => Object.fromEntries(PARTS.map(([k]) => [k, v[k].bank.trim() ? { bank: v[k].bank.trim(), rate: v[k].rate.trim(), checked: v[k].ok || !kept(k) || !!q?.[k]?.checked } : null])) as Record<PartKey, { bank: string; rate: string; checked: boolean } | null>;
  /** A typed end date counts as checked. */
  const checked = () => [...(q?.toCheck.includes('validUntil') && (okUntil || !checkUntil) ? ['validUntil' as const] : []), ...(checkMatch && okMatch ? ['match' as const] : [])];
  const store = (done?: string) => act({ type: 'saveQuote', line: l.id, parts: parts(), validUntil: until || null, fundingCode: code.trim() || null, checked: checked() }, done);
  const save = async () => {
    const bad = problem(false);
    if (bad) { setError(bad); return; }
    if (!dirty) { close(); return; }
    if (await store(`The quote of ${l.name} is saved`)) close();
  };
  const give = async () => {
    const bad = problem(true);
    if (bad) { setError(bad); return; }
    if (dirty && !(await store())) return;
    if (await act({ type: 'giveGoAhead', lines: [l.id] }, `Go-ahead given for ${l.name}`)) close();
  };
  const takeBack = async () => { if (await act({ type: 'takeBackGoAhead', line: l.id }, `The go-ahead for ${l.name} is taken back`)) close(); };
  const from = !q ? null : q.source === 'email' ? `Read from the email of finance${q.receivedAt ? `, ${when(q.receivedAt)}` : ''}.` : q.source === 'banks' ? `Chosen from the bank replies${q.by ? ` by ${q.by}` : ''}.` : `Typed${q.by ? ` by ${q.by}` : ' by hand'}${q.receivedAt ? `, ${when(q.receivedAt)}` : ''}.`;

  return (
    <Drawer open={open} onOpenChange={(o) => { if (!o) close(); }} title={`Funding quote for ${bankName(m, l)}`} description={`${l.name}, ${qtyText(l.qty)}, ${lineValue(l)}`}
      footer={<>
        <FooterError>{error}</FooterError>
        <Button onClick={close}>{edit ? 'Cancel' : 'Close'}</Button>
        {q?.goAhead && canGo && !l.locked && <Button variant="danger" icon="undo" busy={busy} onClick={takeBack}>Take back the go-ahead</Button>}
        {edit && <Button variant={canGo ? 'secondary' : 'primary'} icon="save" busy={busy} onClick={save}>Save quote</Button>}
        {edit && canGo && l.state !== 'missing' && <Button variant="primary" icon="check" busy={busy} onClick={give}>Give go-ahead</Button>}
      </>}>
      <div className="space-y-4">
        {from && <Callout tone="info" icon={q?.source === 'email' ? 'mail' : 'info'} action={q?.mailId && <Button size="sm" onClick={() => nav(`/mailbox?id=${q.mailId}`)}>Open the email</Button>}>{from}</Callout>}
        {edit && q && (q.doubts.length > 0 || checkMatch) && (
          <Callout tone="warn" title="This quote does not fit the LC line exactly">
            {q.doubts.length > 0 ? <ul className="space-y-1">{q.doubts.map((x) => <li key={x}>{x}</li>)}</ul> : `Please check that the email is about ${l.name}.`}
            {checkMatch && <div className="mt-3"><Checkbox checked={okMatch} onChange={(x) => { setError(''); setOkMatch(x); }} label={`I checked that this quote is for ${l.name}`} /></div>}
          </Callout>)}
        {q?.goAhead && <Callout tone="ok" title={q.goAhead.byEmail ? 'Finance gave the go-ahead with the quote email' : 'Finance gave the go-ahead'}>{q.goAhead.by}, {when(q.goAhead.at)}.{l.locked ? ' The LC application is with the bank, so the quote cannot be changed.' : ''}</Callout>}
        {PARTS.map(([k, name]) => {
          const p = q?.[k];
          if (!edit) return <div key={k} className="grid grid-cols-2 gap-4 rounded-md border border-line px-4 py-3"><Fact label={name}>{p ? p.rate ?? 'Rate hidden' : 'Not used'}</Fact>{p && <Fact label="Bank">{p.bank}</Fact>}{termsText(p?.terms) && <p className="col-span-2 text-sm text-ink-600">{termsText(p?.terms)}</p>}</div>;
          const low = toTick(k);
          return (
            <fieldset key={k} className={cn('rounded-md border px-4 pb-4 pt-2', low && !v[k].ok ? 'border-warn-line bg-warn-soft/40' : 'border-line')}>
              <legend className="flex items-center gap-2 px-1 text-sm font-semibold">{name}{low && p?.confidence != null && <Confidence value={p.confidence} thresholds={th} checked={v[k].ok} />}</legend>
              <div className="grid gap-3 sm:grid-cols-2">
                <Field label="Bank">{(id) => <Input id={id} maxLength={120} list="quote-banks" value={v[k].bank} onChange={(e) => set(k, { bank: e.target.value, ok: false })} />}</Field>
                <Field label="Rate">{(id) => <Input id={id} maxLength={200} value={v[k].rate} onChange={(e) => set(k, { rate: e.target.value, ok: false })} />}</Field>
              </div>
              {kept(k) && termsText(p?.terms) && <p className="mt-2 text-sm text-ink-600">{termsText(p?.terms)}</p>}
              {low && <div className="mt-3"><Checkbox checked={v[k].ok} onChange={(ok) => set(k, { ok })} label="I checked this value with the email" /></div>}
            </fieldset>);
        })}
        <datalist id="quote-banks">{m.banks.map((b) => <option key={b.id} value={b.name} />)}</datalist>
        {edit ? (
          <div className="grid gap-4 sm:grid-cols-2">
            <div><Field label="Valid until" hint={`${l.date ? `The LC date is ${when(l.date)}. ` : ''}Leave it empty if the quote has no end date.`}>{(id, d) => <DateInput id={id} aria-describedby={d} value={until} onChange={(x) => { setError(''); setUntil(x); }} />}</Field>
              {checkUntil && <div className="mt-3"><Checkbox checked={okUntil} onChange={(x) => { setError(''); setOkUntil(x); }} label={until ? 'I checked this date with the email' : 'I checked that the quote has no end date'} /></div>}</div>
            <Field label="Funding code" hint="Only if the bank gives one.">{(id, d) => <Input id={id} aria-describedby={d} maxLength={80} value={code} onChange={(e) => setCode(e.target.value)} />}</Field>
          </div>
        ) : <div className="grid grid-cols-2 gap-4 px-1"><Fact label="Valid until">{q?.validUntil ? when(q.validUntil) : q ? 'No end date' : 'No quote yet'}</Fact><Fact label="Funding code">{q?.fundingCode ?? 'None'}</Fact></div>}
        {q && <Statement l={l} canEdit={canEdit} />}
        {edit && <p className="text-sm text-ink-600">Leave a part empty if it is not used for this LC.</p>}
      </div>
    </Drawer>
  );
}

/** The bank's confirmation cost statement: any file finance or treasury attaches to the quote. */
function Statement({ l, canEdit }: { l: PlanLine; canEdit: boolean }) {
  const { t, act, busy } = useWork();
  const up = useUpload();
  const file = l.quote?.costStatement;
  const attach = async (x: File) => {
    try {
      const kept = await up.mutateAsync([x, 'cost_statement', t.id]);
      if (kept.fileId) await act({ type: 'setCostStatement', line: l.id, fileId: kept.fileId }, 'The cost statement is attached');
    } catch (e) { notifyError(e); }
  };
  if (!file && !canEdit) return null;
  return (
    <div className="flex flex-wrap items-center gap-2 border-t border-line pt-4">
      <span className="min-w-40 flex-1 text-base">{file ? file.name : <span className="text-ink-600">No cost statement is attached.</span>}</span>
      {file && <OpenFile id={file.fileId} label="Open" size="sm" />}
      {canEdit && <FileButton size="sm" accept="" busy={up.isPending || busy} onFile={(x) => void attach(x)}>{file ? 'Replace' : 'Attach cost statement'}</FileButton>}
      {file && canEdit && <Button size="sm" variant="ghost" disabled={busy} onClick={() => act({ type: 'setCostStatement', line: l.id, fileId: null }, 'The cost statement is taken off the quote')}>Remove</Button>}
    </div>
  );
}
