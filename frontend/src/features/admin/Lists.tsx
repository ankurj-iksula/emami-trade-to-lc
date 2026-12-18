// Purpose: the list of OGL statuses and the company settings (LC applicant, address of finance, copy
// address, the second check of the LC documents, asking banks from the system). Saved values are used by steps 4 and 5 at once and go to the audit log.
import { useState } from 'react';
import { useAccess, useCompany, useLists, useSaveCompany, useSaveLists } from '@/api';
import type { Company, Lists } from '@/api/types';
import { Button, IconButton } from '@/components/ui/Button';
import { Card, CardBody, CardFooter, CardHeader } from '@/components/ui/Card';
import { ErrorState, Skeleton } from '@/components/ui/display';
import { Field, Input, Switch, Textarea } from '@/components/ui/form';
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
function ListCard({ field, text: s }: { field: 'oglStatuses'; text: ListText }) {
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

type Values = Omit<Company, 'mailDomain'>;

function CompanyForm({ saved }: { saved: Company }) {
  const save = useSaveCompany();
  const { canEdit } = useAccess('admin');
  const { mailDomain, ...start } = saved;
  const [c, setC] = useState<Values>(start);
  const dirty = (Object.keys(start) as (keyof Values)[]).some((k) => c[k] !== start[k]);
  const set = (p: Partial<Values>) => setC((x) => ({ ...x, ...p }));
  const mail = (v: string) => v.trim().toLowerCase();
  /** Both addresses stay inside the company. */
  const bad = (v: string) => (mail(v) && !(/^[^@\s]+@[^@\s]+$/.test(mail(v)) && mail(v).endsWith(`@${mailDomain.toLowerCase()}`)) ? `Use an address that ends in @${mailDomain}.` : undefined);
  const errCc = bad(c.rfqCc), errFin = bad(c.financeEmail);
  const submit = () => save.mutate([{ ...c, applicant: c.applicant.trim(), rfqCc: mail(c.rfqCc), financeEmail: mail(c.financeEmail) }], { onSuccess: () => notify('Company settings saved', { description: 'They are used from now on. The change is in the audit log.' }), onError: notifyError });
  return (
    <>
      <CardBody className="grid gap-x-6 gap-y-5 md:grid-cols-2">
        <Field label="LC applicant (field 50)" hint="The name and address printed as the applicant on every new LC draft.">
          {(id, d) => <Textarea id={id} aria-describedby={d} maxLength={APPLICANT_CHARS} value={c.applicant} readOnly={!canEdit} onChange={(e) => set({ applicant: e.target.value })} />}
        </Field>
        <div className="space-y-5">
          <Field label="Email address of finance" error={errFin} hint="The requests for the go-ahead go to this address. The quote requests go there too, while the system does not ask the banks.">
            {(id, d) => <Input id={id} aria-describedby={d} invalid={!!errFin} inputMode="email" maxLength={254} value={c.financeEmail} readOnly={!canEdit} onChange={(e) => set({ financeEmail: e.target.value })} />}
          </Field>
          <Field label="Copy address for emails to banks" error={errCc} hint="Gets a copy of every quote request sent to a bank. Leave it empty for no copy.">
            {(id, d) => <Input id={id} aria-describedby={d} invalid={!!errCc} inputMode="email" maxLength={254} value={c.rfqCc} readOnly={!canEdit} onChange={(e) => set({ rfqCc: e.target.value })} />}
          </Field>
        </div>
        <div className="space-y-1.5"><Switch checked={c.packCheck} disabled={!canEdit} onChange={(packCheck) => set({ packCheck })} label="A second person approves the LC documents here" />
          <p className="text-sm text-ink-500">{c.packCheck ? 'On: the documents can go to the bank only after a different user approves them in the system.' : 'Off: the check is done on paper, when the documents are signed.'}</p></div>
        <div className="space-y-1.5"><Switch checked={c.askBanks} disabled={!canEdit} onChange={(askBanks) => set({ askBanks })} label="Ask banks for quotes from the system" />
          <p className="text-sm text-ink-500">{c.askBanks ? 'On: finance checks and sends the quote request to each bank in step 4, and compares the replies there.' : 'Off: the system asks finance by email, and finance asks the banks itself. The final quote comes back by email.'}</p></div>
      </CardBody>
      {canEdit && (
        <CardFooter>
          <span className="text-sm text-ink-500">{dirty ? 'Unsaved changes' : 'No changes'}</span>
          <div className="ml-auto flex gap-2">
            <Button disabled={!dirty} onClick={() => setC(start)}>Discard</Button>
            <Button variant="primary" icon="save" disabled={!dirty || !!errCc || !!errFin} busy={save.isPending} onClick={submit}>Save settings</Button>
          </div>
        </CardFooter>
      )}
    </>
  );
}

/** Company settings and OGL statuses, below the email templates. */
export function AdminLists() {
  const company = useCompany();
  return (
    <div className="mt-6 space-y-6">
      <Card>
        <CardHeader title="Company settings" meta="Used on LC drafts, emails and the approval of LC documents" />
        {company.isPending ? <CardBody><Skeleton className="h-24" /></CardBody>
          : company.error ? <CardBody><ErrorState error={company.error} onRetry={() => void company.refetch()} /></CardBody>
            : <CompanyForm key={JSON.stringify(company.data)} saved={company.data} />}
      </Card>
      <ListCard field="oglStatuses" text={OGL} />
    </div>
  );
}
