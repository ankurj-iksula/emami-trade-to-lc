// Purpose: Step 4, financing (Treasury). The financing request the system made when the vessel was
// approved: bank lines from the Bank Master with the quantity for each, RFQs built from each bank's
// RFQ template and sent only from the email drawer, the quote comparison with every value editable,
// and the approval by a different user. After approval the trade team sees the approved values here.
// Rules (BRD step 4 and the open-question defaults): the total must be within the contract quantity
// plus or minus tolerance (Q9); no total cost and no ranking (Q-S4-A05-1); an expired quote, a missing
// quote or a missing funding code blocks approval (Q-S4-F08-1, Q-S4-F03-1); a different user approves
// (Q-S4-A06-1); reopening puts the LC drafts on hold (Q-S4-A07-1). Bank limits are not part of step 4.
// A substituted vessel closes the request and the system makes a new one; the closed requests stay
// below the current one, read only, with their reason (Q-S4-M04-1).
import { Fragment, useMemo, useState, type ReactNode } from 'react';
import { todayIso } from '@/lib/clock';
import { Link } from 'react-router';
import { useAccess, useCompany, useLists, useMails, useTemplates } from '@/api';
import { qtyBand } from '@/api/domain';
import type { Bank, EmailDraft, Financing, Quote, QuoteKey, Template, TradeDetail } from '@/api/types';
import { ActionBar } from '@/components/layout/AppShell';
import { Button, IconButton, LinkButton } from '@/components/ui/Button';
import { Card, CardBody, CardHeader, Fact } from '@/components/ui/Card';
import { Badge, Callout, Empty, StateText } from '@/components/ui/display';
import { OpenFile } from '@/components/ui/files';
import { DateInput, Input, Select } from '@/components/ui/form';
import { Icon } from '@/components/ui/Icon';
import { Drawer, Tip } from '@/components/ui/overlay';
import { Table, TBody, Td, TFoot, Th, THead, Tr } from '@/components/ui/table';
import { fmt, mt, plural, when } from '@/lib/format';
import { useExcelExport } from '@/features/mis/excel';
import { useLookups, useWork } from './context';
import { EmailDrawer } from './shared';

// ---- Rules shown on screen (the server checks the same) ----------------------------------------

const expired = (q: Quote | null | undefined) => !!q?.validUntil && q.validUntil < todayIso();
const total = (f: Financing) => f.banks.reduce((s, b) => s + (f.alloc[b] ?? 0), 0);

/** Every reason the allocation cannot be submitted or approved yet. */
function problems(t: TradeDetail, f: Financing, name: (b: string) => string): string[] {
  if (!f.banks.length) return ['Add at least one bank.'];
  const out: string[] = [];
  const band = qtyBand(t); const sum = total(f);
  if (sum < band.lo || sum > band.hi) out.push(`The total is ${fmt(sum)} MT. It must be between ${fmt(band.lo)} and ${fmt(band.hi)} MT.`);
  for (const b of f.banks) {
    const q = f.quotes[b];
    if (!(f.alloc[b] > 0)) out.push(`${name(b)} has no quantity. Enter a quantity or remove the bank.`);
    if (!q) { out.push(`${name(b)} has no quote. Wait for the reply or type the quote by hand.`); continue; }
    if (!q.fundingCode?.trim()) out.push(`${name(b)} has no funding code.`);
    if (expired(q)) out.push(`The ${name(b)} quote is past its validity date. Record a new quote or a validity extension from the bank.`);
  }
  return out;
}

/** What the Bank Master lacks for an RFQ to this bank (Q-S4-M01-1, Q-P-M14-1). */
function missingSetup(bank: Bank, templates: Template[] | undefined) {
  const out: string[] = [];
  if (!bank.rfqTemplateId || (templates && !templates.some((x) => x.id === bank.rfqTemplateId))) out.push('RFQ email template');
  if (!bank.email?.trim()) out.push('contact email');
  return out;
}

/** The RFQ email from the bank's template. Unknown placeholders stay visible so the user sees them. */
function rfqDraft(tpl: Template, bank: Bank, t: TradeDetail, f: Financing, supplier: string, commodity: string, user: string, cc: string): EmailDraft {
  const qty = f.alloc[bank.id] ?? 0;
  const v: Record<string, string> = {
    trade: t.id, contract: f.contractNo ?? '', vessel: f.vessel ?? '', bank: bank.name, bank_contact: `${bank.name} trade finance team`,
    supplier, commodity, qty: fmt(qty), quantity: fmt(qty), amount: t.price ? fmt(qty * t.price) : '', price: t.price ? fmt(t.price) : '', tenor: t.payment, user,
    currency: 'USD', shipment_to: t.shipment.split(' to ').at(-1)?.trim() ?? '',
  };
  const fill = (s: string) => s.replace(/\{(\w+)\}/g, (all, k: string) => (k in v ? v[k] : all));
  let body = fill(tpl.body); let subject = fill(tpl.subject);
  if (f.contractNo && !body.includes(f.contractNo)) {
    const ref = `Contract: ${f.contractNo}\nVessel: ${f.vessel ?? ''}`;
    const i = body.indexOf('\n\n');
    body = i >= 0 ? `${body.slice(0, i + 2)}${ref}\n\n${body.slice(i + 2)}` : `${ref}\n\n${body}`;
  }
  if (f.contractNo && !subject.includes(f.contractNo)) subject = `${subject} - contract ${f.contractNo}`;
  return { to: bank.email, cc, subject, body, attachments: [] };
}

const pctText = (n: number) => `${n.toFixed(2)}%`;
const bps = (n: number) => `${Math.round(n * 100)} bps`;
const SOURCE: Record<Quote['source'], string> = { email: 'From the email', attachment: 'From the attachment', scanned: 'Scanned letter', hand: 'Typed by hand' };

// ---- Small pieces --------------------------------------------------------------------------

/** Allocated quantity: shown with separators, saved when the field is left or Enter is pressed. */
function QtyInput({ bank, value }: { bank: Bank; value: number }) {
  const { act } = useWork();
  const shownQty = value ? fmt(value) : '';
  const [v, setV] = useState(shownQty);
  const commit = () => {
    const n = Number(v.replace(/[,\s]/g, ''));
    if (v.trim() !== '' && Number.isFinite(n) && n !== value) {
      setV(fmt(n));
      void act({ type: 'setAllocation', bank: bank.id, qty: n }).then((ok) => { if (!ok) setV(shownQty); });
    } else setV(shownQty);
  };
  return <Input aria-label={`Allocated quantity for ${bank.name} in MT`} inputMode="numeric" placeholder="Quantity" value={v} onChange={(e) => setV(e.target.value)} onBlur={commit} onKeyDown={(e) => e.key === 'Enter' && commit()} className="num w-28 text-right" />;
}

function shown(k: QuoteKey, v: string | number): ReactNode {
  if (k === 'confPct') return <><span className="num whitespace-nowrap">{pctText(Number(v))} per year</span><span className="num block text-sm text-ink-500">{bps(Number(v))}</span></>;
  if (k === 'marginPct') return <span className="num whitespace-nowrap">{pctText(Number(v))}</span>;
  if (k === 'tenorDays') return <span className="num whitespace-nowrap">{fmt(Number(v))} days</span>;
  if (k === 'validUntil') return <span className="whitespace-nowrap">{when(String(v))}</span>;
  if (k === 'fundingCode') return <span className="whitespace-nowrap">{String(v)}</span>;
  return String(v);
}

function RefRateInput({ value, onCommit, label }: { value: string; onCommit: (v: string) => void; label: string }) {
  const rates = useLists().data?.referenceRates ?? [];
  const known = rates.includes(value);
  const [picked, setPick] = useState<string | null>(null);
  const pick = picked ?? (value ? (known ? value : 'Other') : '');
  const [typed, setOther] = useState<string | null>(null);
  const other = typed ?? (known ? '' : value);
  return (
    <div className="flex w-32 flex-col gap-2">
      {rates.length > 0 && <Select label={label} value={pick} placeholder="Choose" onChange={(p) => { setPick(p); if (p !== 'Other') onCommit(p); }}
        options={[...rates.map((r) => ({ value: r, label: r })), { value: 'Other', label: 'Other (type the name)' }]} />}
      {(pick === 'Other' || rates.length === 0) && <Input aria-label={`${label}, name as the bank wrote it`} value={other} onChange={(e) => setOther(e.target.value)} onBlur={() => other.trim() && onCommit(other.trim())} onKeyDown={(e) => e.key === 'Enter' && other.trim() && onCommit(other.trim())} />}
    </div>
  );
}

/** One quote value: shows it, notes a Treasury edit with the value in the reply, and lets Treasury change it. */
function QuoteValue({ bank, k, q, edit, label }: { bank: Bank; k: QuoteKey; q: Quote | null; edit: boolean; label: string }) {
  const { act } = useWork();
  const raw = q ? q[k] : null;
  const value = raw == null || raw === '' ? null : raw;
  const [editing, setEditing] = useState(false);
  const [v, setV] = useState(value == null ? '' : String(value));
  const ariaLabel = `${label} for ${bank.name}`;
  const commit = (next: string) => {
    setEditing(false);
    const n = next.trim();
    if (n === (value == null ? '' : String(value))) return;
    void act({ type: 'editQuote', bank: bank.id, key: k, value: n === '' ? null : n }).then((ok) => { if (!ok) setV(value == null ? '' : String(value)); });
  };
  const hint = q ? (q.source === 'hand' ? 'Not entered' : 'Not in reply') : 'Type here';
  const input = k === 'refRate'
    ? <RefRateInput value={v} label={ariaLabel} onCommit={commit} />
    : k === 'validUntil'
      ? <DateInput aria-label={ariaLabel} value={v} onChange={(iso) => { setV(iso); commit(iso); }} className="w-36" />
      : <Input aria-label={ariaLabel} inputMode={k === 'confPct' || k === 'marginPct' || k === 'tenorDays' ? 'decimal' : undefined} placeholder={hint}
          value={v} autoFocus={editing} onChange={(e) => setV(e.target.value)} onBlur={() => commit(v)}
          onKeyDown={(e) => { if (e.key === 'Enter') commit(v); if (e.key === 'Escape') { setV(value == null ? '' : String(value)); setEditing(false); } }}
          className={k === 'remarks' ? 'w-full max-w-xl' : k === 'fundingCode' ? 'w-36' : 'w-28'} />;
  const e = q?.edits[k];
  if (edit && (editing || value == null)) return input;
  if (value == null) return <span className="text-sm text-ink-500">{q ? hint : 'No quote'}</span>;
  return (
    <div className="min-w-0 space-y-1">
      <div className="flex items-start gap-1">
        <div className="min-w-0">{shown(k, value)}</div>
        {edit && <IconButton size="sm" icon="edit" label={`Change ${ariaLabel}`} onClick={() => { setV(String(value)); setEditing(true); }} className="-mt-1.5 shrink-0" />}
      </div>
      {e && <p className="max-w-48 text-xs text-ink-500">Edited, was {e.from == null ? 'empty' : k === 'validUntil' ? when(e.from) : e.from} in the reply ({e.by}, {when(e.at)})</p>}
    </div>
  );
}

/** Shows one email from the mailbox: the RFQ that was sent, or the bank's reply. */
function MailDrawer({ id, onClose }: { id: string | null; onClose: () => void }) {
  const mails = useMails();
  const mail = mails.data?.find((x) => x.id === id);
  return (
    <Drawer open={!!id} onOpenChange={(o) => !o && onClose()} title={mail?.box === 'out' ? 'RFQ email sent' : 'Bank reply'}
      description={mail ? `${mail.box === 'out' ? 'Sent' : 'Received'} ${when(mail.time)}` : undefined}>
      {mails.isPending ? <p className="text-base text-ink-600">Loading the email.</p> : !mail ? <p className="text-base text-ink-600">This email is not in the mailbox list.</p> : (
        <div className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <Fact label={mail.box === 'out' ? 'To' : 'From'}>{mail.from}</Fact>
            <Fact label="Subject">{mail.subject}</Fact>
          </div>
          <div className="whitespace-pre-wrap rounded-md border border-line bg-surface-2 px-4 py-3 text-base">{mail.body}</div>
          {mail.file && <div className="flex flex-wrap items-center gap-3 text-base"><Icon name="file" className="text-ink-500" />{mail.file}{mail.scanned && <Badge>Scanned</Badge>}<OpenFile id={mail.fileId} label="Open the attachment" size="sm" /></div>}
        </div>
      )}
    </Drawer>
  );
}

// ---- Sections ------------------------------------------------------------------------------

function RfqCell({ bank, f, edit, onPrepare, onOpenMail }: { bank: Bank; f: Financing; edit: boolean; onPrepare: () => void; onOpenMail: (id: string) => void }) {
  const templates = useTemplates().data;
  const admin = useAccess('admin').canEdit;
  const missing = missingSetup(bank, templates);
  const st = f.rfq[bank.id] ?? 'none';
  const q = f.quotes[bank.id];
  const sentAt = f.rfqSentAt[bank.id]; const mail = f.rfqMail[bank.id];
  const noQty = !(f.alloc[bank.id] > 0);
  if (missing.length && st !== 'received') {
    return (
      <div className="space-y-1">
        <StateText tone="bad">RFQ cannot be sent</StateText>
        <p className="text-sm text-ink-600">The Bank Master has no {missing.join(' and no ')} for this bank. The administrator must add it first.</p>
        {admin && <Link to="/admin/banks" className="text-sm font-medium text-brand-700 hover:underline">Open the Bank Master</Link>}
      </div>
    );
  }
  const sendBtn = (text: string) => edit && <Button size="sm" icon="send" disabled={noQty} title={noQty ? 'Enter a quantity first' : undefined} onClick={onPrepare}>{text}</Button>;
  return (
    <div className="flex flex-col items-start gap-2">
      <div>
        {st === 'none' && <StateText tone="neutral">No RFQ sent</StateText>}
        {st === 'failed' && <StateText tone="bad">RFQ not sent</StateText>}
        {st === 'sent' && <StateText tone="neutral">{!q ? 'Waiting for the reply' : q.source === 'hand' ? 'Sent. The quote was typed by hand' : 'New RFQ sent, waiting for the reply'}</StateText>}
        {st === 'received' && <StateText tone="ok">Reply received {when(q?.receivedAt)}</StateText>}
        {st === 'failed' && edit && <p className="text-sm text-ink-600">The mailbox could not send it.</p>}
        {sentAt && st !== 'failed' && <p className="text-sm text-ink-500">RFQ sent {when(sentAt)}</p>}
        {q?.qtyChanged && <p className="text-sm text-ink-600">The quantity changed after the bank quoted.{edit && ' Decide whether to send a new RFQ.'}</p>}
        {noQty && edit && st !== 'received' && <p className="text-sm text-ink-500">Enter a quantity before you send the RFQ.</p>}
      </div>
      {(edit || mail) && (
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
          {st === 'none' && sendBtn('Prepare RFQ')}
          {st === 'failed' && sendBtn('Send RFQ again')}
          {(st === 'sent' || st === 'received') && q?.qtyChanged && sendBtn('Send a new RFQ')}
          {st === 'sent' && !q?.qtyChanged && sendBtn('Send RFQ again')}
          {mail && st !== 'failed' && <LinkButton className="text-sm" onClick={() => onOpenMail(mail)}>View the sent email</LinkButton>}
        </div>
      )}
    </div>
  );
}

function BankLines({ f, edit, onPrepare, onOpenMail }: { f: Financing; edit: boolean; onPrepare: (b: Bank) => void; onOpenMail: (id: string) => void }) {
  const { t, m, act, confirm, busy } = useWork();
  const { bank } = useLookups();
  const [pick, setPick] = useState('');
  const band = qtyBand(t); const sum = total(f); const inBand = sum >= band.lo && sum <= band.hi;
  const options = m.banks.filter((b) => b.role === 'Issuing' && !f.banks.includes(b.id)).map((b) => ({ value: b.id, label: b.swift ? `${b.name} (${b.swift})` : b.name }));
  const add = () => { if (pick) void act({ type: 'addAllocationBank', bank: pick }, `${bank(pick).name} added`).then((ok) => ok && setPick('')); };
  return (
    <Card className="overflow-hidden">
      <CardHeader level={3} title="Bank allocation" meta={`The total must be between ${fmt(band.lo)} and ${fmt(band.hi)} MT: the contract quantity of ${mt(t.qty, t.tol)}.`} />
      {f.banks.length === 0 ? (
        <Empty icon="bank" title="No bank is on the allocation yet">{edit ? 'Add the banks that will issue the LC tranches, then enter the quantity for each bank.' : 'Treasury adds the banks that will issue the LC tranches and the quantity for each bank.'}</Empty>
      ) : (
        <Table label="Bank allocation">
          <THead><Th>Bank</Th><Th num>Allocated (MT)</Th><Th>RFQ</Th>{edit && <Th><span className="sr-only">Remove</span></Th>}</THead>
          <TBody>{f.banks.map((id) => {
            const b = bank(id); const qty = f.alloc[id] ?? 0;
            return (
              <Tr key={id}>
                <Td label="Bank" strong><div><span className="block">{b.name}</span><span className="block text-sm font-normal text-ink-500">{[b.swift, b.branch].filter(Boolean).join(', ')}</span></div></Td>
                <Td label="Allocated (MT)" num>{edit ? <div className="flex justify-end max-md:justify-start"><QtyInput key={qty} bank={b} value={qty} /></div> : fmt(qty)}</Td>
                <Td label="RFQ"><RfqCell bank={b} f={f} edit={edit} onPrepare={() => onPrepare(b)} onOpenMail={onOpenMail} /></Td>
                {edit && <Td className="w-12 text-right"><IconButton size="sm" icon="x" label={`Remove ${b.name}`} disabled={busy}
                  onClick={() => confirm({ title: `Remove ${b.name} from the allocation?`, body: f.quotes[id] || f.rfq[id] === 'sent' ? 'Its RFQ and quote stay in the trade log and the mailbox, but they are no longer part of this allocation.' : 'You can add the bank again later.', confirm: 'Remove bank', danger: true }, () => act({ type: 'removeAllocationBank', bank: id }, `${b.name} removed`))} /></Td>}
              </Tr>);
          })}</TBody>
          <TFoot>
            <Td className="font-medium">Total allocated</Td>
            <Td label="Allocated (MT)" num className={inBand ? 'text-ok' : 'text-bad'}>{fmt(sum)}</Td>
            <Td label="Band" colSpan={edit ? 2 : 1}>{inBand ? <StateText tone="ok">Within the contract quantity and tolerance</StateText> : <StateText tone="bad">{sum < band.lo ? `${fmt(band.lo - sum)} MT below the allowed total` : `${fmt(sum - band.hi)} MT above the allowed total`}</StateText>}</Td>
          </TFoot>
        </Table>
      )}
      {edit && (
        <CardBody className="flex flex-wrap items-end gap-3 border-t border-line">
          {options.length ? (<>
            <div className="w-full sm:w-80"><Select label="Bank to add" placeholder="Choose a bank from the Bank Master" value={pick} onChange={setPick} options={options} /></div>
            <Button icon="plus" disabled={!pick} busy={busy} onClick={add}>Add bank</Button>
          </>) : <p className="text-sm text-ink-600">{m.banks.length ? 'Every issuing bank in the Bank Master is on the allocation.' : 'No banks yet. An administrator adds them in Admin, Banks and templates.'}</p>}
          {m.banks.length > 0 && <p className="basis-full text-sm text-ink-500">Only issuing banks in the Bank Master can be added. The administrator keeps that list.</p>}
        </CardBody>
      )}
    </Card>
  );
}

const COLS: { k: QuoteKey; label: string }[] = [
  { k: 'fundingCode', label: 'Funding code' }, { k: 'confPct', label: 'Confirmation cost' }, { k: 'tenorDays', label: 'Tenor (days)' },
  { k: 'marginPct', label: 'Margin (%)' }, { k: 'refRate', label: 'Reference rate' }, { k: 'validUntil', label: 'Valid until' },
];

const NO_QUOTE: Record<string, string> = { sent: 'Waiting for the reply', failed: 'RFQ not sent', none: 'No RFQ sent', received: 'No quote read' };

/** Where the quote came from, as one quiet line under the bank name. */
function QuoteSource({ q, st, edit, onOpenMail }: { q: Quote | null; st: string; edit: boolean; onOpenMail: (id: string) => void }) {
  if (!q) return <span className="block text-sm font-normal text-ink-500">{NO_QUOTE[st] ?? 'No quote'}{edit && '. Type the quote by hand if you have it.'}</span>;
  return (
    <span className="block text-sm font-normal text-ink-500">
      {SOURCE[q.source]}, {q.source === 'hand' ? 'started' : 'received'} {when(q.receivedAt)}
      {q.mailId && <LinkButton className="block text-sm" onClick={() => onOpenMail(q.mailId!)}>Open the email</LinkButton>}
      {st === 'sent' && q.source !== 'hand' && <span className="block">A new RFQ was sent. These values are from the earlier reply.</span>}
    </span>
  );
}

function QuoteComparison({ f, edit, onOpenMail }: { f: Financing; edit: boolean; onOpenMail: (id: string) => void }) {
  const { bank } = useLookups();
  return (
    <Card>
      <CardHeader level={3} title="Quote comparison" meta="Values are read from each bank's reply. Check them against the email."
        actions={<Tip content="A value that is not in the reply stays empty; nothing is guessed. Confirmation cost is a percent per year and all amounts are in USD. If a bank quotes a charge in another currency, record it in USD and note the original in the remarks. The system does not rank the banks or add up a total cost."><IconButton size="sm" icon="info" label="About the quote values" /></Tip>} />
      {f.banks.length === 0 ? <Empty icon="coins" title="No quotes to compare yet">Quotes appear here when the banks on the allocation reply to the RFQ.</Empty> : (
        <Table label="Quote comparison">
          <THead><Th>Bank</Th>{COLS.map((c) => <Th key={c.k} className="px-3">{c.label}</Th>)}</THead>
          <TBody>{f.banks.map((id) => {
            const b = bank(id); const q = f.quotes[id]; const st = f.rfq[id] ?? 'none';
            const badge = expired(q) ? <Badge tone="bad">Validity passed</Badge> : q?.qtyChanged ? <Badge tone="warn">Quantity changed</Badge> : null;
            return (
              <Fragment key={id}>
              <Tr className="border-b-0 max-md:rounded-b-none max-md:border-b-0">
                <Td label="Bank" strong><div className="min-w-0 space-y-1 md:w-38">{b.name}{badge && <span className="block">{badge}</span>}<QuoteSource q={q} st={st} edit={edit} onOpenMail={onOpenMail} /></div></Td>
                {COLS.map((c) => <Td key={c.k} label={c.label} className="md:px-3"><QuoteValue key={`${id}-${c.k}-${String(q?.[c.k] ?? '')}`} bank={b} k={c.k} q={q} edit={edit} label={c.label} /></Td>)}
              </Tr>
              {/* Remarks take a second line across the value columns, so the table fits the card. */}
              <Tr className="max-md:mt-0! max-md:rounded-t-none max-md:border-t-0 max-md:pt-0">
                <Td className="max-md:hidden" />
                <Td label="Remarks" colSpan={COLS.length} className="md:px-3 md:pb-4 md:pt-0">
                  <div className="flex min-w-0 flex-1 items-start gap-2"><span className="shrink-0 text-sm text-ink-500 max-md:hidden">Remarks</span><div className="min-w-0 flex-1 text-sm"><QuoteValue key={`${id}-remarks-${q?.remarks ?? ''}`} bank={b} k="remarks" q={q} edit={edit} label="Remarks" /></div></div>
                </Td>
              </Tr>
              </Fragment>);
          })}</TBody>
        </Table>
      )}
    </Card>
  );
}

function ApprovedValues({ f, action }: { f: Financing; action?: ReactNode }) {
  const { bank } = useLookups();
  return (
    <Card className="overflow-hidden">
      <CardHeader level={3} title="Approved allocation" meta={`${f.preparedBy ? `Prepared by ${f.preparedBy}. ` : ''}Approved by ${f.approvedBy ?? 'not recorded'}, ${when(f.approvedAt)}. Used for the LC drafts in step 5.`} actions={action} />
      <Table label="Approved allocation">
        <THead><Th>Bank</Th><Th num>Allocated (MT)</Th><Th>Funding code</Th><Th>Confirmation cost</Th><Th num>Tenor (days)</Th><Th num>Margin (%)</Th><Th>Reference rate</Th></THead>
        <TBody>{f.banks.map((id) => { const q = f.quotes[id]; return (
          <Tr key={id}>
            <Td label="Bank" strong>{bank(id).name}</Td>
            <Td label="Allocated (MT)" num>{fmt(f.alloc[id] ?? 0)}</Td>
            <Td label="Funding code">{q?.fundingCode ?? ''}</Td>
            <Td label="Confirmation cost">{q?.confPct != null ? <span className="num">{pctText(q.confPct)} per year ({bps(q.confPct)})</span> : ''}</Td>
            <Td label="Tenor (days)" num>{q?.tenorDays != null ? fmt(q.tenorDays) : ''}</Td>
            <Td label="Margin (%)" num>{q?.marginPct != null ? pctText(q.marginPct) : ''}</Td>
            <Td label="Reference rate">{q?.refRate ?? ''}</Td>
          </Tr>); })}</TBody>
        <TFoot><Td className="font-medium">Total</Td><Td label="Allocated (MT)" num>{fmt(total(f))}</Td><Td colSpan={5} /></TFoot>
      </Table>
    </Card>
  );
}

const RFQ_TEXT: Record<string, string> = { none: 'No RFQ sent', sent: 'RFQ sent, no reply', received: 'Reply received', failed: 'RFQ not sent' };

/** Closed earlier requests, newest first. Read only: nothing on them can be changed (Q-S4-M04-1). */
function EarlierRequests({ list }: { list: Financing[] }) {
  const { bank } = useLookups();
  if (!list.length) return null;
  return (
    <section aria-labelledby="earlier-requests" className="space-y-3 pt-2">
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <h3 id="earlier-requests" className="text-md font-semibold text-ink-800">Earlier requests</h3>
        <p className="text-sm text-ink-500">Closed and kept for the record. Nothing on them can be changed.</p>
      </div>
      {list.map((c) => (
        <Card key={c.id} className="overflow-hidden bg-surface-2 shadow-none">
          <CardHeader level={3} title={`Vessel ${c.vessel ?? 'not recorded'}`} meta={`Made ${when(c.createdAt)}. Closed ${when(c.closedAt)}.`} actions={<Badge>Closed</Badge>} />
          <CardBody className="text-base text-ink-800">{c.closedReason ? `${c.closedReason.replace(/\.$/, '')}.` : 'The request was closed.'}</CardBody>
          {c.banks.length === 0 ? <CardBody className="border-t border-line text-sm text-ink-500">No bank was added before it was closed.</CardBody> : (
            <Table label={`Banks on the closed request for ${c.vessel ?? 'the earlier vessel'}`}>
              <THead><Th>Bank</Th><Th num>Allocated (MT)</Th><Th>RFQ</Th><Th>Funding code</Th></THead>
              <TBody>{c.banks.map((id) => (
                <Tr key={id}>
                  <Td label="Bank" strong>{bank(id).name}</Td>
                  <Td label="Allocated (MT)" num>{fmt(c.alloc[id] ?? 0)}</Td>
                  <Td label="RFQ"><div>{RFQ_TEXT[c.rfq[id] ?? 'none']}{c.rfqSentAt[id] && <span className="block text-sm text-ink-500">Sent {when(c.rfqSentAt[id])}</span>}</div></Td>
                  <Td label="Funding code">{c.quotes[id]?.fundingCode ?? <span className="text-sm text-ink-500">No quote</span>}</Td>
                </Tr>))}</TBody>
              <TFoot><Td className="font-medium">Total</Td><Td label="Allocated (MT)" num>{fmt(total(c))}</Td><Td colSpan={2} /></TFoot>
            </Table>
          )}
        </Card>
      ))}
    </section>
  );
}

/** Action bar status with a link to the list of open points. */
function PointsStatus({ n, text }: { n: number; text?: string }) {
  return <>{plural(n, 'point')} to resolve. {text && `${text} `}<LinkButton onClick={() => document.getElementById('before-approval')?.scrollIntoView({ behavior: 'smooth', block: 'center' })}>Show</LinkButton></>;
}

// ---- The step ------------------------------------------------------------------------------

export function Step4() {
  const { t, act, confirm, busy, canEdit, roleNote, me } = useWork();
  const { bank, supplier, commodity } = useLookups();
  const templates = useTemplates().data;
  const excel = useExcelExport();
  const [rfqFor, setRfqFor] = useState<Bank | null>(null);
  const [mailId, setMailId] = useState<string | null>(null);
  const f = t.financing;
  const tpl = rfqFor ? templates?.find((x) => x.id === rfqFor.rfqTemplateId) : undefined;
  const cc = useCompany().data?.rfqCc ?? '';
  const draft = useMemo(() => (rfqFor && tpl && f ? rfqDraft(tpl, rfqFor, t, f, supplier.name, commodity.name, me?.name ?? 'Treasury', cc) : null), [rfqFor, tpl, f, t, supplier.name, commodity.name, me?.name, cc]);

  // When every request is closed the server sends the newest closed one as the current request.
  const closed = f?.status === 'closed';
  const earlier = closed ? [f, ...(t.closedFinancing ?? [])] : t.closedFinancing ?? [];
  if (!f || closed) return (
    <div className="space-y-6">
      {closed ? <Card><Empty icon="coins" title="A new financing request is needed">The last request is closed. The system makes a new one when a vessel is approved in step 3.</Empty></Card> : <Card><Empty icon="coins" title="The financing request is made when the vessel is approved">It is linked to the confirmed contract and the approved vessel. Treasury then adds the banks, sends the RFQs and compares the quotes here.</Empty></Card>}
      <EarlierRequests list={earlier} />
    </div>
  );

  const edit = canEdit && f.status === 'open';
  const name = (b: string) => bank(b).name;
  const list = problems(t, f, name);
  const mine = !!f.preparedBy && (f.preparedBy === me?.name || f.preparedBy === me?.id);
  const prepare = (b: Bank) => {
    if (!templates?.some((x) => x.id === b.rfqTemplateId)) return;
    setRfqFor(b);
  };

  return (
    <>
      <div className="space-y-6">
        {roleNote && <Callout tone="neutral" icon="lock">{roleNote}</Callout>}
        <Card>
          <CardHeader level={3} title="Financing request" meta={`Made by the system on ${when(f.createdAt)}`}
            actions={<Button size="sm" icon="excel" busy={excel.busyView === 'allocation'} onClick={() => excel.run('allocation', { trade: t.id }, f.banks.length)}>Export to Excel</Button>} />
          <CardBody className="grid grid-cols-2 gap-x-6 gap-y-4 md:grid-cols-4">
            <Fact label="Contract"><Link to={`/trades/${t.id}/2`} className="text-brand-700 hover:underline">{f.contractNo ?? 'Not recorded'}</Link></Fact>
            <Fact label="Vessel"><Link to={`/trades/${t.id}/3`} className="text-brand-700 hover:underline">{f.vessel ?? 'Not recorded'}</Link></Fact>
            <Fact label="Status">{f.status === 'approved' ? <StateText tone="ok">Approved</StateText> : f.status === 'submitted' ? <StateText tone="info">Waiting for approval</StateText> : f.returnReason ? <StateText tone="warn">Returned for changes</StateText> : <StateText tone={canEdit ? 'info' : 'neutral'}>{canEdit ? 'Open, with you' : 'Treasury is preparing it'}</StateText>}</Fact>
            <Fact label="Banks and total"><span className="num">{plural(f.banks.length, 'bank')}, {fmt(total(f))} MT</span></Fact>
          </CardBody>
        </Card>

        {earlier.length > 0 && f.banks.length === 0 && <Callout tone="info" title="A new request for the new vessel">{earlier[0].closedReason ? `${earlier[0].closedReason.replace(/\.$/, '')}. ` : ''}Add the banks again and send new RFQs. The earlier request is listed below for reference.</Callout>}
        {f.status === 'open' && f.returnReason && <Callout tone="warn" title="The allocation was returned for changes">{f.returnReason} Correct it and submit it again.</Callout>}
        {f.status === 'submitted' && (
          <Callout tone="info" title={`Submitted for approval by ${f.preparedBy ?? 'not recorded'}, ${when(f.submittedAt)}`}>
            {mine ? 'A different user with change rights on financing approves it or returns it with a reason. It cannot be changed while it waits.' : canEdit ? 'Check the banks, quantities and quotes below, then approve the allocation or return it with a reason.' : 'Treasury or Finance approves it. Its values are not yet approved for the LC drafts.'}
          </Callout>
        )}
        {f.status === 'approved' && <ApprovedValues f={f} action={canEdit && <Button size="sm" icon="undo" onClick={() => confirm({
              title: 'Reopen the approved allocation?', danger: true, icon: 'undo', confirm: 'Reopen allocation', reasonLabel: 'Why are you reopening it?',
              body: t.packs.some((p) => p.state !== 'cancelled') ? 'Every LC draft made from it is put on hold. The drafts are kept, and can be made again after the allocation is approved again.' : 'The allocation goes back to Treasury for changes and must be approved again.',
            }, (reason) => act({ type: 'reopenAllocation', reason }, 'Allocation reopened'))}>Reopen allocation</Button>} />}
        <BankLines f={f} edit={edit} onPrepare={prepare} onOpenMail={setMailId} />
        <QuoteComparison f={f} edit={edit} onOpenMail={setMailId} />

        {f.status !== 'approved' && list.length > 0 && (
          <Card className="scroll-mt-20" aria-labelledby="before-approval">
            <CardHeader id="before-approval" level={3} title="Before approval" meta={plural(list.length, 'point') + ' to resolve'} />
            <CardBody><ul className="space-y-2">{list.map((p) => <li key={p} className="flex gap-2 text-base"><Icon name="alert" className="mt-0.5 size-4 shrink-0 text-warn" />{p}</li>)}</ul></CardBody>
          </Card>
        )}

        <EarlierRequests list={earlier} />
      </div>

      <MailDrawer id={mailId} onClose={() => setMailId(null)} />
      {rfqFor && draft && <EmailDrawer open={!!rfqFor} onOpenChange={(o) => !o && setRfqFor(null)} title={`RFQ to ${rfqFor.name}`} draft={draft} sendLabel="Send RFQ"
        send={(email) => act({ type: 'sendRfq', bank: rfqFor.id, email }, `RFQ sent to ${rfqFor.name}`)} />}

      {canEdit && f.status === 'open' && (
        <ActionBar tone={list.length ? 'warn' : 'ok'} status={list.length ? <PointsStatus n={list.length} /> : 'The allocation is ready. A different user approves it.'}>
          <Button variant="primary" icon="send" busy={busy} disabled={list.length > 0} title={list.length ? list[0] : undefined}
            onClick={() => confirm({ title: 'Submit the allocation for approval?', body: 'A different user with change rights on financing approves it or returns it. It cannot be changed while it waits.', confirm: 'Submit for approval' }, () => act({ type: 'submitAllocation' }, 'Allocation submitted for approval'))}>Submit for approval</Button>
        </ActionBar>
      )}
      {canEdit && f.status === 'submitted' && (
        mine ? (
          <ActionBar status="You submitted this allocation. A different user must approve it or return it.">{null}</ActionBar>
        ) : (
          <ActionBar tone={list.length ? 'warn' : 'ok'} status={list.length ? <PointsStatus n={list.length} text="Return it with a reason." /> : 'Every bank has a valid quote. Approve the allocation or return it.'}
            more={[{ label: 'Return with a reason', danger: true, icon: 'undo', disabled: busy, onClick: () => confirm({ title: 'Return the allocation?', body: 'It goes back to the person who submitted it, with your reason.', confirm: 'Return allocation', reasonLabel: 'Why are you returning it?', danger: true, icon: 'undo' }, (reason) => act({ type: 'returnAllocation', reason }, 'Allocation returned')) }]}>
            <Button variant="primary" icon="check" busy={busy} disabled={list.length > 0} title={list.length ? list[0] : undefined}
              onClick={() => confirm({ title: 'Approve the allocation?', body: 'The banks, quantities, funding codes and confirmation costs become the input for the LC drafts in step 5. Your name and the time are saved.', confirm: 'Approve allocation', icon: 'check' }, () => act({ type: 'approveAllocation' }, 'Allocation approved', { description: 'Step 5 is open for the LC drafts.' }))}>Approve allocation</Button>
          </ActionBar>
        )
      )}
    </>
  );
}
