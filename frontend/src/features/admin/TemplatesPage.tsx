// Purpose: edit the email templates the system sends (RFQ to bank, LC pack to bank). Placeholders
// in braces are filled from the trade when the email is drafted; the preview fills them from a
// real trade so the admin can see the result before saving. Also the list of OGL statuses users
// pick from on each LC draft; it starts empty, and while it is empty users type the status (Q-S5-F18-1).
// Inputs: templates, trades and masters. Output: the saved template (logged in the audit log).
// Errors: an unknown placeholder or an empty subject blocks saving with a message under the field.
import { useMemo, useRef, useState } from 'react';
import { useAccess, useMasters, useSaveTemplate, useTemplates, useTrades, useMe } from '@/api';
import type { Masters, Template, Trade } from '@/api/types';
import { byRef, tradeValue } from '@/api/domain';
import { Button } from '@/components/ui/Button';
import { Card, CardBody, CardFooter, CardHeader } from '@/components/ui/Card';
import { ErrorState, PageSkeleton } from '@/components/ui/display';
import { Field, Input, Segmented, Select, Textarea } from '@/components/ui/form';
import { notify, notifyError } from '@/components/ui/toast';
import { cn } from '@/lib/cn';
import { fmt } from '@/lib/format';
import { AdminLists } from './Lists';
import { AdminGate, AdminHeader, useUrlParam } from './shared';

const TOKENS: [string, string][] = [
  ['trade', 'Trade number'], ['supplier', 'Supplier name'], ['commodity', 'Commodity'], ['qty', 'Quantity in MT'],
  ['amount', 'LC amount in USD'], ['tenor', 'Tenor'], ['contract', 'Contract number'], ['vessel', 'Approved vessel'], ['shipment_to', 'Latest shipment date'], ['currency', 'Currency, always USD'], ['bank', 'Bank name'], ['bank_contact', 'Bank contact'], ['account', 'Emami account number'], ['user', 'Your name'],
];
const KNOWN = new Set(TOKENS.map(([k]) => k));
const unknownTokens = (s: string) => [...s.matchAll(/\{([^}]*)\}/g)].map((m) => m[1]).filter((k) => !KNOWN.has(k));

function sampleValues(t: Trade | undefined, m: Masters | undefined, user: string): Record<string, string> {
  if (!t || !m) return {};
  return {
    trade: t.id, supplier: byRef(m.suppliers, t.supplier)?.name ?? t.supplier,
    commodity: ((c) => c?.code || c?.name)(byRef(m.commodities, t.commodity)) ?? t.commodity, qty: t.qty ? fmt(t.qty) : '', amount: tradeValue(t) ? fmt(tradeValue(t)) : '',
    tenor: /\d+\s*days[^,.;]*/i.exec(t.payment)?.[0] ?? '', contract: t.contractNo ?? '', vessel: m.vessels.find((v) => v.imo === t.vessel)?.name ?? t.vessel ?? '', currency: 'USD', shipment_to: t.shipment.split(' to ').at(-1) ?? '', bank: m.banks.find((b) => b.role === 'Issuing')?.name ?? '', user,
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

function Editor({ tpl, values }: { tpl: Template; values: Record<string, string> }) {
  const { canEdit } = useAccess('admin');
  const [draft, setDraft] = useState(tpl);
  const [tried, setTried] = useState(false);
  const body = useRef<HTMLTextAreaElement>(null);
  const save = useSaveTemplate();
  const dirty = draft.subject !== tpl.subject || draft.body !== tpl.body;
  const badSubject = unknownTokens(draft.subject), badBody = unknownTokens(draft.body);
  const subjectErr = !draft.subject.trim() ? 'Please enter a subject.' : badSubject.length ? `Unknown merge field: {${badSubject[0]}}` : undefined;
  const bodyErr = !draft.body.trim() ? 'Please enter the email text.' : badBody.length ? `Unknown merge field: {${badBody[0]}}` : undefined;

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
      onSuccess: () => notify(`${tpl.name} saved`, { description: 'New emails use this text. Emails already sent are not changed.', undo: () => save.mutate([tpl], { onError: notifyError }) }),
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
          {canEdit && <div>
            <div className="text-sm font-medium text-ink-800">Merge fields</div>
            <div className="mt-2 flex flex-wrap gap-2">
              {TOKENS.map(([k, label]) => (
                <button key={k} type="button" onClick={() => insert(k)} title={label}
                  className="rounded-md border border-line bg-surface-2 px-2 py-1 font-mono text-xs text-ink-800 hover:border-brand-300 hover:bg-brand-50">{`{${k}}`}</button>
              ))}
            </div>
          </div>}
        </CardBody>
        {canEdit && <CardFooter>
          <span className="text-sm text-ink-500">{dirty ? 'Unsaved changes' : 'No changes'}</span>
          <div className="ml-auto flex gap-2">
            <Button disabled={!dirty} onClick={() => { setDraft(tpl); setTried(false); }}>Discard</Button>
            <Button variant="primary" icon="save" disabled={!dirty} busy={save.isPending} onClick={submit}>Save template</Button>
          </div>
        </CardFooter>}
      </Card>
      <Card>
        <CardHeader title="Preview" meta={values.trade ? `Filled from trade ${values.trade}` : 'Merge fields shown as written'} level={3} />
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
  const values = useMemo(() => sampleValues(t, masters.data, me.data?.name ?? ''), [t, masters.data, me.data]);
  if (tq.isPending) return <PageSkeleton />;
  if (tq.error) return <ErrorState error={tq.error} onRetry={() => tq.refetch()} />;
  const tpl = tq.data.find((x) => x.id === sel) ?? tq.data[0];

  return (
    <>
      <AdminHeader title="Email templates and lists" description="The text of the emails the system drafts for banks, the company details and the lists users pick from. Words in braces are filled from the trade." />
      <div className="mb-6 flex flex-wrap items-center gap-3">
        <Segmented label="Template" value={tpl?.id ?? ''} onChange={setSel} options={tq.data.map((x) => ({ value: x.id, label: x.name }))} />
        {trades.data && trades.data.length > 0 && (
          <div className="flex items-center gap-2 sm:ml-auto">
            <span className="whitespace-nowrap text-sm text-ink-600">Preview with</span>
            <div className="w-full sm:w-36"><Select label="Preview with trade" value={t?.id ?? ''} onChange={setTradeId} options={trades.data.map((x) => ({ value: x.id, label: x.id }))} /></div>
          </div>
        )}
      </div>
      {tpl && <Editor key={tpl.id + tpl.subject + tpl.body} tpl={tpl} values={values} />}
      <AdminLists />
    </>
  );
}
