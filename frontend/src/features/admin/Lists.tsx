// Purpose: the admin lists (OGL statuses, reference rates) and the company values (LC applicant,
// RFQ copy address). Saved values are used by steps 4 and 5 at once and go to the audit log.
import { useState } from 'react';
import { useAccess, useCompany, useLists, useSaveCompany, useSaveLists } from '@/api';
import type { Company, Lists } from '@/api/types';
import { Button, IconButton } from '@/components/ui/Button';
import { Card, CardBody, CardFooter, CardHeader } from '@/components/ui/Card';
import { ErrorState, Skeleton } from '@/components/ui/display';
import { Field, Input, Textarea } from '@/components/ui/form';
import { notify, notifyError } from '@/components/ui/toast';

const APPLICANT_CHARS = 400;
const same = (a: string, b: string) => a.toLowerCase() === b.toLowerCase();

interface ListText { title: string; meta: string; empty: string; add: string; button: string; hint: string; required: string; repeated: string }

const OGL: ListText = {
  title: 'OGL statuses', meta: 'Users pick one of these on each LC draft',
  empty: 'The list is empty. Until a status is added here, users type the OGL status on each LC draft.',
  add: 'Add a status', button: 'Add status', hint: 'Drafts that already carry a status keep it.',
  required: 'Enter the status as it should appear on the LC documents.', repeated: 'This status is already in the list.',
};
const RATES: ListText = {
  title: 'Reference rates', meta: 'Users pick one of these on each bank quote',
  empty: 'The list is empty. Until a rate is added here, users type the name of the reference rate on each quote.',
  add: 'Add a reference rate', button: 'Add rate', hint: 'Quotes that already carry a rate keep it.',
  required: 'Enter the name of the rate.', repeated: 'This rate is already in the list.',
};

function ListCard({ field, text: s }: { field: 'oglStatuses' | 'referenceRates'; text: ListText }) {
  const lists = useLists();
  const save = useSaveLists();
  const { canEdit } = useAccess('admin');
  const [text, setText] = useState('');
  const [tried, setTried] = useState(false);
  const cur = lists.data?.[field] ?? [];
  const value = text.trim();
  const repeated = cur.some((x) => same(x, value));
  const err = !tried ? undefined : !value ? s.required : /[,;]/.test(value) ? 'Add one entry at a time, without a comma.' : repeated ? s.repeated : undefined;
  const store = (next: string[], done: string, then?: () => void) => {
    if (!lists.data) return;
    save.mutate([{ ...lists.data, [field]: next } as Lists], { onSuccess: () => { notify(done, { description: 'The change is in the audit log.' }); then?.(); }, onError: notifyError });
  };
  const add = () => {
    setTried(true);
    if (!value || repeated || /[,;]/.test(value)) return;
    store([...cur, value], `${value} added`, () => { setText(''); setTried(false); });
  };
  return (
    <Card>
      <CardHeader title={s.title} meta={s.meta} />
      <CardBody className="space-y-4">
        {lists.isPending ? <Skeleton className="h-16" /> : lists.error ? <ErrorState error={lists.error} onRetry={() => void lists.refetch()} /> : (
          <>
            {cur.length === 0 ? <p className="text-base text-ink-600">{s.empty}</p> : (
              <ul className="divide-y divide-line rounded-md border border-line">
                {cur.map((x) => (
                  <li key={x} className="flex items-center gap-3 px-3 py-2 text-base">
                    <span className="min-w-0 flex-1">{x}</span>
                    {canEdit && <IconButton size="sm" icon="x" label={`Remove ${x}`} onClick={() => store(cur.filter((y) => y !== x), `${x} removed`)} />}
                  </li>
                ))}
              </ul>
            )}
            {canEdit && (
              <Field label={s.add} error={err} hint={s.hint}>
                {(id, d) => (
                  <div className="flex flex-wrap gap-2">
                    <Input id={id} aria-describedby={d} invalid={!!err} maxLength={120} value={text} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') add(); }} className="min-w-0 flex-1" />
                    <Button icon="plus" busy={save.isPending} onClick={add}>{s.button}</Button>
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

function CompanyForm({ saved }: { saved: Company }) {
  const save = useSaveCompany();
  const { canEdit } = useAccess('admin');
  const [c, setC] = useState({ applicant: saved.applicant, rfqCc: saved.rfqCc });
  const dirty = c.applicant !== saved.applicant || c.rfqCc !== saved.rfqCc;
  const cc = c.rfqCc.trim().toLowerCase();
  const err = cc && !(/^[^@\s]+@[^@\s]+$/.test(cc) && cc.endsWith(`@${saved.mailDomain.toLowerCase()}`)) ? `Use an address that ends in @${saved.mailDomain}.` : undefined;
  const submit = () => save.mutate([{ applicant: c.applicant.trim(), rfqCc: cc }], { onSuccess: () => notify('Company details saved', { description: 'New LC drafts and RFQ emails use them.' }), onError: notifyError });
  return (
    <>
      <CardBody className="grid gap-x-6 gap-y-4 md:grid-cols-2">
        <Field label="LC applicant (field 50)" hint="The name and address printed as the applicant on every new LC draft.">
          {(id, d) => <Textarea id={id} aria-describedby={d} maxLength={APPLICANT_CHARS} value={c.applicant} readOnly={!canEdit} onChange={(e) => setC({ ...c, applicant: e.target.value })} />}
        </Field>
        <Field label="Copy address for RFQ emails" error={err} hint="Gets a copy of every RFQ sent to a bank. Leave it empty for no copy.">
          {(id, d) => <Input id={id} aria-describedby={d} invalid={!!err} inputMode="email" value={c.rfqCc} readOnly={!canEdit} onChange={(e) => setC({ ...c, rfqCc: e.target.value })} />}
        </Field>
      </CardBody>
      {canEdit && (
        <CardFooter>
          <span className="text-sm text-ink-500">{dirty ? 'Unsaved changes' : 'No changes'}</span>
          <div className="ml-auto flex gap-2">
            <Button disabled={!dirty} onClick={() => setC({ applicant: saved.applicant, rfqCc: saved.rfqCc })}>Discard</Button>
            <Button variant="primary" icon="save" disabled={!dirty || !!err} busy={save.isPending} onClick={submit}>Save details</Button>
          </div>
        </CardFooter>
      )}
    </>
  );
}

/** Company values, OGL statuses and reference rates, below the email templates. */
export function AdminLists() {
  const company = useCompany();
  return (
    <div className="mt-6 space-y-6">
      <Card>
        <CardHeader title="Company details" meta="Used on LC drafts and RFQ emails" />
        {company.isPending ? <CardBody><Skeleton className="h-24" /></CardBody>
          : company.error ? <CardBody><ErrorState error={company.error} onRetry={() => void company.refetch()} /></CardBody>
            : <CompanyForm key={company.data.applicant + company.data.rfqCc} saved={company.data} />}
      </Card>
      <div className="grid items-start gap-6 xl:grid-cols-2">
        <ListCard field="oglStatuses" text={OGL} />
        <ListCard field="referenceRates" text={RATES} />
      </div>
    </div>
  );
}
