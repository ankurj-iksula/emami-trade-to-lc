// Purpose: edit the email templates the system sends (quote request to finance, quote request to a bank, LC documents to a bank). Placeholders
// in braces are filled from the trade when the email is drafted; the preview fills them from a
// real trade so the admin can see the result before saving. Also the list of OGL statuses users
// pick from on each LC draft; it starts empty, and while it is empty users type the status (Q-S5-F18-1).
// A bank can have its own quote request text; a bank without one uses the shared text.
// Inputs: templates, trades and masters. Output: the saved template (logged in the audit log).
// Errors: an unknown placeholder or an empty subject blocks saving with a message under the field.
import { useMemo, useRef, useState } from 'react';
import { useAccess, useMasters, useSaveTemplate, useTemplates, useTrades, useMe } from '@/api';
import type { Masters, Template, Trade } from '@/api/types';
import { byRef, tradeValue } from '@/api/domain';
import { Button } from '@/components/ui/Button';
import { Card, CardBody, CardFooter, CardHeader } from '@/components/ui/Card';
import { Callout, ErrorState, PageSkeleton } from '@/components/ui/display';
import { Field, Input, Segmented, Select, Textarea } from '@/components/ui/form';
import { notify, notifyError } from '@/components/ui/toast';
import { cn } from '@/lib/cn';
import { fmt } from '@/lib/format';
import { tradeText } from '@/features/trades/TradeRef';
import { AdminLists } from './Lists';
import { AdminGate, AdminHeader, useUrlParam } from './shared';

const TOKENS: [string, string][] = [
  ['trade', 'Trade number'], ['supplier', 'Supplier name'], ['commodity', 'Commodity'], ['qty', 'Quantity in MT'],
  ['amount', 'LC amount in USD'], ['tenor', 'Tenor'], ['contract', 'Contract number'], ['vessel', 'Approved vessel'], ['shipment_to', 'Latest shipment date'], ['currency', 'Currency, always USD'], ['bank', 'Bank name'], ['bank_contact', 'Bank contact'], ['account', 'Emami account number'], ['user', 'Your name'], ['lines', 'The LC lines of the request'], ['parts', 'Parts of the quote asked for'],
];
/** The RFQ text every bank uses until it has its own, and the ID of one bank's own text. */
const SHARED_RFQ = 'rfq';
const OWN_RFQ = 'rfq_bank_';
/** The fields the server fills in each template. It refuses any other field when the text is saved. */
const REQUEST_FIELDS = ['contract', 'supplier', 'lines'];
/** The amount and the quantity are part of {lines}: one email can ask for several LC lines. */
const BANK_FIELDS = ['contract', 'bank', 'commodity', 'supplier', 'shipment_to', 'lines', 'parts'];
const tokensIn = (s: string) => [...s.matchAll(/\{([^}]*)\}/g)].map((m) => m[1]);
function fieldsOf(tpl: Template): [string, string][] {
  const offered = tpl.id === 'quote_request' ? REQUEST_FIELDS : tpl.id === SHARED_RFQ || tpl.id.startsWith(OWN_RFQ) ? BANK_FIELDS : TOKENS.map(([k]) => k).filter((k) => k !== 'lines' && k !== 'parts');
  // A field the saved text already uses stays allowed.
  const used = new Set([...offered, ...tokensIn(tpl.subject + tpl.body)]);
  return TOKENS.filter(([k]) => used.has(k));
}
const KNOWN = new Set(TOKENS.map(([k]) => k));

function sampleValues(t: Trade | undefined, m: Masters | undefined, user: string, bankId?: string): Record<string, string> {
  if (!t || !m) return {};
  return {
    trade: t.id, ref: tradeText(t), supplier: byRef(m.suppliers, t.supplier)?.name ?? t.supplier,
    commodity: ((c) => c?.code || c?.name)(byRef(m.commodities, t.commodity)) ?? t.commodity, qty: t.qty ? fmt(t.qty) : '', amount: tradeValue(t) ? fmt(tradeValue(t)) : '',
    tenor: /\d+\s*days[^,.;]*/i.exec(t.payment)?.[0] ?? '', contract: t.contractNo ?? '', vessel: m.vessels.find((v) => v.imo === t.vessel)?.name ?? t.vessel ?? '', currency: 'USD', shipment_to: t.shipment.split(' to ').at(-1) ?? '', bank: m.banks.find((b) => (bankId ? b.id === bankId : b.role === 'Issuing'))?.name ?? '', user,
  };
}

function Preview({ text, values }: { text: string; values: Record<string, string> }) {
  const parts = text.split(/(\{[^}]*\})/g);
  return <>{parts.map((p, i) => {
    const k = /^\{([^}]*)\}$/.exec(p)?.[1];
    if (k == null) return <span key={i}>{p}</span>;
    const v = values[k];
    return v ? <mark key={i} className="rounded-sm bg-brand-50 px-0.5 text-ink-950">{v}</mark>
      : <mark key={i} className={cn('rounded-sm px-0.5', KNOWN.has(k) ? 'bg-surface-3 text-ink-600' : 'bg-bad-soft text-bad')}>{p}</mark>;
  })}</>;
}

/** isNew: the bank has no text of its own yet; the editor starts from the shared one and saving makes it. */
function Editor({ tpl, values, isNew }: { tpl: Template; values: Record<string, string>; isNew?: boolean }) {
  const { canEdit } = useAccess('admin');
  const [draft, setDraft] = useState(tpl);
  const [tried, setTried] = useState(false);
  const body = useRef<HTMLTextAreaElement>(null);
  const save = useSaveTemplate();
  const dirty = draft.subject !== tpl.subject || draft.body !== tpl.body;
  const fields = fieldsOf(tpl);
  const unknown = (text: string) => tokensIn(text).filter((k) => !fields.some(([f]) => f === k));
  const badSubject = unknown(draft.subject), badBody = unknown(draft.body);
  const subjectErr = !draft.subject.trim() ? 'Please enter a subject.' : badSubject.length ? `This template has no field {${badSubject[0]}}. Use the fields below.` : undefined;
  const bodyErr = !draft.body.trim() ? 'Please enter the email text.' : badBody.length ? `This template has no field {${badBody[0]}}. Use the fields below.` : undefined;

  const insert = (k: string) => {
    const el = body.current; const tok = `{${k}}`;
    const at = el ? el.selectionStart : draft.body.length;
    const next = draft.body.slice(0, at) + tok + draft.body.slice(el ? el.selectionEnd : at);
    setDraft({ ...draft, body: next });
    requestAnimationFrame(() => { el?.focus(); el?.setSelectionRange(at + tok.length, at + tok.length); });
  };
  const submit = () => {
    setTried(true);
    if (subjectErr || bodyErr) return;
    save.mutate([draft], {
      onSuccess: () => notify(`${tpl.name} saved`, { description: isNew ? 'Quote requests to this bank use this text from now on.' : 'New emails use this text. Emails already sent are not changed.', undo: isNew ? undefined : () => save.mutate([tpl], { onError: notifyError }) }),
      onError: notifyError,
    });
  };

  return (
    <div className="grid items-start gap-6 xl:grid-cols-2">
      <Card>
        <CardHeader title={canEdit ? 'Edit' : 'Template text'} meta={tpl.used} level={3} />
        <CardBody className="space-y-4">
          <Field label="Subject" error={tried ? subjectErr : undefined}>
            {(id, d) => <Input id={id} aria-describedby={d} value={draft.subject} invalid={tried && !!subjectErr} readOnly={!canEdit} onChange={(e) => setDraft({ ...draft, subject: e.target.value })} />}
          </Field>
          <Field label="Email text" error={tried ? bodyErr : undefined} hint={canEdit ? 'Click a merge field below to insert it where the cursor is.' : undefined}>
            {(id, d) => <Textarea ref={body} id={id} aria-describedby={d} value={draft.body} invalid={tried && !!bodyErr} readOnly={!canEdit} rows={14} className="font-sans"
              onChange={(e) => setDraft({ ...draft, body: e.target.value })} />}
          </Field>
          {fields.some(([k]) => k === 'lines') && !draft.body.includes('{lines}') && <Callout tone="warn" title="This text does not name the LC lines">{'Add the field {lines}. It is filled with the bank, amount, quantity, payment and LC date of each LC line.'}</Callout>}
          {canEdit && <div>
            <div className="text-sm font-medium text-ink-800">Merge fields</div>
            <div className="mt-2 flex flex-wrap gap-2">
              {fields.map(([k, label]) => (
                <button key={k} type="button" onClick={() => insert(k)} title={label}
                  className="rounded-md border border-line bg-surface-2 px-2 py-1 font-mono text-xs text-ink-800 hover:border-brand-300 hover:bg-brand-50">{`{${k}}`}</button>
              ))}
            </div>
          </div>}
        </CardBody>
        {canEdit && <CardFooter>
          <span className="text-sm text-ink-500">{dirty ? 'Unsaved changes' : isNew ? 'This is the shared text. Change it for this bank and save.' : 'No changes'}</span>
          <div className="ml-auto flex gap-2">
            <Button disabled={!dirty} onClick={() => { setDraft(tpl); setTried(false); }}>Discard</Button>
            <Button variant="primary" icon="save" disabled={!dirty} busy={save.isPending} onClick={submit}>Save template</Button>
          </div>
        </CardFooter>}
      </Card>
      <Card>
        <CardHeader title="Preview" meta={values.trade ? `Filled from trade ${values.ref}` : 'Merge fields shown as written'} level={3} />
        <CardBody>
          <div className="text-sm text-ink-500">Subject</div>
          <div className="mt-0.5 font-medium"><Preview text={draft.subject} values={values} /></div>
          <div className="mt-4 whitespace-pre-wrap rounded-md border border-line bg-surface-2 p-4 font-sans text-base leading-relaxed"><Preview text={draft.body} values={values} /></div>
          <p className="mt-3 text-sm text-ink-500">Grey merge fields are filled when the email is drafted for a trade. Red ones are not known and must be fixed before saving.</p>
        </CardBody>
      </Card>
    </div>
  );
}

export default function TemplatesPage() {
  return <AdminGate title="Email templates and lists"><TemplatesPageBody /></AdminGate>;
}

function TemplatesPageBody() {
  const tq = useTemplates(); const trades = useTrades(); const masters = useMasters(); const me = useMe();
  const [sel, setSel] = useUrlParam('t');
  const [tradeId, setTradeId] = useState('');
  const t = trades.data?.find((x) => x.id === (tradeId || trades.data?.[0]?.id));
  const bankId = sel.startsWith(OWN_RFQ) ? sel.slice(OWN_RFQ.length) : undefined;
  const values = useMemo(() => sampleValues(t, masters.data, me.data?.name ?? '', bankId), [t, masters.data, me.data, bankId]);
  if (tq.isPending) return <PageSkeleton />;
  if (tq.error) return <ErrorState error={tq.error} onRetry={() => tq.refetch()} />;
  const main = tq.data.filter((x) => !x.id.startsWith(OWN_RFQ));
  const shared = main.find((x) => x.id === SHARED_RFQ);
  const banks = (masters.data?.banks ?? []).filter((b) => b.role === 'Issuing');
  const bank = banks.find((b) => b.id === bankId);
  const own = bank && tq.data.find((x) => x.id === sel);
  // A bank without its own text opens on a copy of the shared one; saving gives the bank its own.
  const tpl = own ?? (bank && shared ? { ...shared, id: OWN_RFQ + bank.id, name: `Quote request to ${bank.name}`, used: 'Step 4, for this bank only after you save it' } : main.find((x) => x.id === sel) ?? main[0]);
  const rfq = !!shared && (!!bank || tpl?.id === SHARED_RFQ);

  return (
    <>
      <AdminHeader title="Email templates and lists" description="The text of the emails to finance and to banks, the company settings and the OGL statuses users pick from. Words in braces are filled from the trade." />
      <div className="mb-6 flex flex-wrap items-center gap-3">
        <Segmented label="Template" value={bank ? SHARED_RFQ : tpl?.id ?? ''} onChange={setSel} options={main.map((x) => ({ value: x.id, label: x.name }))} />
        {rfq && banks.length > 0 && (
          <div className="flex items-center gap-2">
            <span className="whitespace-nowrap text-sm text-ink-600">Text for</span>
            <div className="w-full sm:w-64"><Select label="Text for" value={bank ? sel : SHARED_RFQ} onChange={setSel} options={[{ value: SHARED_RFQ, label: 'Banks without their own text' },
              ...banks.map((b) => ({ value: OWN_RFQ + b.id, label: `${b.short}${tq.data.some((x) => x.id === OWN_RFQ + b.id) ? ', own text' : ', uses the shared text'}` }))]} /></div>
          </div>
        )}
        {trades.data && trades.data.length > 0 && (
          <div className="flex items-center gap-2 sm:ml-auto">
            <span className="whitespace-nowrap text-sm text-ink-600">Preview with</span>
            <div className="w-full sm:w-52"><Select label="Preview with trade" value={t?.id ?? ''} onChange={setTradeId} options={trades.data.map((x) => ({ value: x.id, label: tradeText(x) }))} /></div>
          </div>
        )}
      </div>
      {tpl && <Editor key={tpl.id + tpl.subject + tpl.body} tpl={tpl} values={values} isNew={!!bank && !own} />}
      <AdminLists />
    </>
  );
}
