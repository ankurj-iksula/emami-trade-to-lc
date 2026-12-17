// Purpose: edit the email templates the system sends (RFQ to bank, LC pack to bank). Placeholders
// in braces are filled from the trade when the email is drafted; the preview fills them from a
// real trade so the admin can see the result before saving. Also the list of OGL statuses users
// pick from on each LC draft; it starts empty, and while it is empty users type the status (Q-S5-F18-1).
// Inputs: templates, trades and masters. Output: the saved template (logged in the audit log).
// Errors: an unknown placeholder or an empty subject blocks saving with a message under the field.
import { useMemo, useRef, useState } from 'react';
import { useAccess, useLists, useMasters, useSaveLists, useSaveTemplate, useTemplates, useTrades, useMe } from '@/api';
import type { Masters, Template, Trade } from '@/api/types';
import { tradeValue } from '@/api/domain';
import { Button } from '@/components/ui/Button';
import { Card, CardBody, CardFooter, CardHeader } from '@/components/ui/Card';
import { ErrorState, PageSkeleton, Skeleton } from '@/components/ui/display';
import { Field, Input, Segmented, Select, Textarea } from '@/components/ui/form';
import { notify, notifyError } from '@/components/ui/toast';
import { cn } from '@/lib/cn';
import { fmt } from '@/lib/format';
import { AdminHeader, useUrlParam } from './shared';

const TOKENS: [string, string][] = [
  ['trade', 'Trade number'], ['supplier', 'Supplier name'], ['commodity', 'Commodity'], ['qty', 'Quantity in MT'],
  ['amount', 'LC amount in USD'], ['tenor', 'Tenor'], ['bank_contact', 'Bank contact'], ['account', 'Emami account number'], ['user', 'Your name'],
];
const KNOWN = new Set(TOKENS.map(([k]) => k));
const unknownTokens = (s: string) => [...s.matchAll(/\{([^}]*)\}/g)].map((m) => m[1]).filter((k) => !KNOWN.has(k));

function sampleValues(t: Trade | undefined, m: Masters | undefined, user: string): Record<string, string> {
  if (!t || !m) return {};
  return {
    trade: t.id, supplier: m.suppliers.find((s) => s.id === t.supplier)?.name ?? t.supplier,
    commodity: ((c) => c?.code || c?.name)(m.commodities.find((c) => c.id === t.commodity)) ?? t.commodity, qty: fmt(t.qty), amount: fmt(tradeValue(t)),
    tenor: t.payment.replace(/^.*usance\s*/i, '') || t.payment, user,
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
    <div className="grid gap-4 xl:grid-cols-2">
      <Card>
        <CardHeader title="Edit" meta={tpl.used} level={3} />
        <CardBody className="space-y-4">
          <Field label="Subject" error={tried ? subjectErr : undefined}>
            {(id, d) => <Input id={id} aria-describedby={d} value={draft.subject} invalid={tried && !!subjectErr} onChange={(e) => setDraft({ ...draft, subject: e.target.value })} />}
          </Field>
          <Field label="Email text" error={tried ? bodyErr : undefined} hint="Click a merge field below to insert it where the cursor is.">
            {(id, d) => <Textarea ref={body} id={id} aria-describedby={d} value={draft.body} invalid={tried && !!bodyErr} rows={14} className="font-mono text-sm"
              onChange={(e) => setDraft({ ...draft, body: e.target.value })} />}
          </Field>
          <div>
            <div className="text-sm font-medium text-ink-800">Merge fields</div>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {TOKENS.map(([k, label]) => (
                <button key={k} type="button" onClick={() => insert(k)} title={label}
                  className="rounded-md border border-line bg-surface-2 px-2 py-1 font-mono text-xs text-ink-800 hover:border-brand-300 hover:bg-brand-50">{`{${k}}`}</button>
              ))}
            </div>
          </div>
        </CardBody>
        <CardFooter>
          <span className="text-sm text-ink-500">{dirty ? 'Unsaved changes' : 'No changes'}</span>
          <div className="ml-auto flex gap-2">
            <Button disabled={!dirty} onClick={() => { setDraft(tpl); setTried(false); }}>Discard</Button>
            <Button variant="primary" icon="save" disabled={!dirty} busy={save.isPending} onClick={submit}>Save template</Button>
          </div>
        </CardFooter>
      </Card>
      <Card>
        <CardHeader title="Preview" meta={values.trade ? `Filled from trade ${values.trade}` : 'Merge fields shown as written'} level={3} />
        <CardBody>
          <div className="text-sm text-ink-500">Subject</div>
          <div className="mt-0.5 font-medium"><Preview text={draft.subject} values={values} /></div>
          <div className="mt-4 whitespace-pre-wrap rounded-md border border-line bg-surface-2 p-4 font-doc text-base leading-relaxed"><Preview text={draft.body} values={values} /></div>
          <p className="mt-3 text-sm text-ink-500">Grey merge fields are filled when the email is drafted for a trade. Red ones are not known and must be fixed before saving.</p>
        </CardBody>
      </Card>
    </div>
  );
}

/** The OGL statuses users pick from on each LC draft. Empty means users type the status. */
function OglStatuses() {
  const lists = useLists();
  const save = useSaveLists();
  const { canEdit } = useAccess('admin');
  const [text, setText] = useState('');
  const [tried, setTried] = useState(false);
  const cur = lists.data?.oglStatuses ?? [];
  const value = text.trim();
  const err = !tried ? undefined : !value ? 'Enter the status as it should appear on the LC documents.' : cur.some((x) => x.toLowerCase() === value.toLowerCase()) ? 'This status is already in the list.' : undefined;
  const store = (next: string[], done: string) => {
    if (!lists.data) return;
    save.mutate([{ ...lists.data, oglStatuses: next }], { onSuccess: () => notify(done, { description: 'The change is in the audit log.' }), onError: notifyError });
  };
  const add = () => {
    setTried(true);
    if (!value || cur.some((x) => x.toLowerCase() === value.toLowerCase())) return;
    store([...cur, value], `${value} added`); setText(''); setTried(false);
  };
  return (
    <Card className="mt-6">
      <CardHeader title="OGL statuses" meta="Users pick one of these on each LC draft" />
      <CardBody className="space-y-4">
        {lists.isPending ? <Skeleton className="h-16" /> : lists.error ? <ErrorState error={lists.error} onRetry={() => void lists.refetch()} /> : (
          <>
            {cur.length === 0
              ? <p className="text-base text-ink-600">The list is empty. Until a status is added here, users type the OGL status on each LC draft.</p>
              : (
                <ul className="divide-y divide-line rounded-md border border-line">
                  {cur.map((x) => (
                    <li key={x} className="flex items-center gap-3 px-3 py-2 text-base">
                      <span className="min-w-0 flex-1">{x}</span>
                      {canEdit && <Button size="sm" variant="ghost" onClick={() => store(cur.filter((y) => y !== x), `${x} removed`)}>Remove</Button>}
                    </li>
                  ))}
                </ul>
              )}
            {canEdit && (
              <Field label="Add a status" error={err} hint="Drafts that already carry a status keep it.">
                {(id, d) => (
                  <div className="flex max-w-xl flex-wrap gap-2">
                    <Input id={id} aria-describedby={d} invalid={!!err} value={text} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') add(); }} className="min-w-0 flex-1" />
                    <Button icon="plus" busy={save.isPending} onClick={add}>Add status</Button>
                  </div>
                )}
              </Field>
            )}
          </>
        )}
      </CardBody>
    </Card>
  );
}

export default function TemplatesPage() {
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
      <AdminHeader title="Email templates and lists" description="The text of the emails the system drafts for banks, and the OGL statuses for LC drafts. Words in braces are filled from the trade." />
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <Segmented label="Template" value={tpl?.id ?? ''} onChange={setSel} options={tq.data.map((x) => ({ value: x.id, label: x.name }))} />
        {trades.data && trades.data.length > 0 && (
          <div className="flex items-center gap-2 sm:ml-auto">
            <span className="text-sm text-ink-600">Preview with</span>
            <div className="w-full sm:w-36"><Select label="Preview with trade" value={t?.id ?? ''} onChange={setTradeId} options={trades.data.map((x) => ({ value: x.id, label: x.id }))} /></div>
          </div>
        )}
      </div>
      {tpl && <Editor key={tpl.id + tpl.subject + tpl.body} tpl={tpl} values={values} />}
      <OglStatuses />
    </>
  );
}
