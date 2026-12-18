// Purpose: the vessel checks of step 3 and the approved class society list. The four checks (IMO
// number, capacity, insurance and class) always run on the server and are explained here. The vessel
// age limit is stored for reference; no check reads it. Open trades use the society list at once.
// Scope: BRD S3-F02 to S3-F07; defaults Q7, Q8, Q-S3-F03-1, Q-S3-F04-1.
// Errors: limits are checked before saving (a whole number from 1 to 100); server errors show a toast.
import { useState } from 'react';
import { useAccess, useLists, useRules, useSaveLists, useSaveRule } from '@/api';
import type { Lists, Rule } from '@/api/types';
import { Button, IconButton } from '@/components/ui/Button';
import { Card, CardHeader } from '@/components/ui/Card';
import { Callout, ErrorState, PageSkeleton } from '@/components/ui/display';
import { Input } from '@/components/ui/form';
import { notify, notifyError } from '@/components/ui/toast';
import { AdminHeader } from './shared';

/** What step 3 checks on every nominated vessel. The rules are fixed on the server. */
const CHECKS = [
  ['IMO number', 'Seven digits with a valid check digit.'],
  ['Capacity', 'The capacity in MT covers the contract quantity plus the tolerance. A capacity in cubic metres is compared by hand.'],
  ['Insurance', 'The P and I cover and the hull cover are valid on the ETA, or today when there is no ETA.'],
  ['Class society', 'The society is on the approved list below.'],
] as const;
const UNIT: Record<string, string> = { age: 'Limit (years)' };
const MAX_LIMIT = 100;

/** One limit the server stores. No check reads it, so the page says it is for reference. */
function LimitRow({ rule, canEdit }: { rule: Rule; canEdit: boolean }) {
  const saved = rule.limit ?? null;
  const [text, setText] = useState(saved == null ? '' : String(saved));
  const save = useSaveRule();
  const unit = UNIT[rule.id] ?? 'Limit';
  const value = text.trim() === '' ? null : Number(text);
  const dirty = value !== saved;
  const err = value != null && (!Number.isInteger(value) || value < 1 || value > MAX_LIMIT) ? `Enter a whole number from 1 to ${MAX_LIMIT}, or leave it empty.` : undefined;
  const put = (limit: number | null) => save.mutateAsync([{ ...rule, on: limit != null, limit }]);
  const commit = (next: number | null) => {
    put(next).then(() => notify(`${rule.name} limit ${next == null ? 'cleared' : 'saved'}`, {
      undo: () => { setText(saved == null ? '' : String(saved)); put(saved).catch(notifyError); },
    }), notifyError);
  };
  return (
    <li className="px-5 py-4">
      <h3 className="text-md font-semibold">{rule.name}</h3>
      {canEdit ? (
        <div className="mt-3 flex flex-wrap items-end gap-3">
          <label className="flex flex-col gap-1.5 text-sm font-medium text-ink-800">{unit}
            <Input type="number" inputMode="numeric" className="num w-32" placeholder="Not set" value={text} invalid={!!err} onChange={(e) => setText(e.target.value)} />
          </label>
          {dirty && <>
            <Button size="sm" variant="ghost" onClick={() => setText(saved == null ? '' : String(saved))}>Discard</Button>
            <Button variant="primary" size="sm" icon="save" busy={save.isPending} disabled={!!err} onClick={() => commit(value)}>Save limit</Button>
          </>}
          {!dirty && saved != null && <Button size="sm" variant="ghost" onClick={() => { setText(''); commit(null); }}>Clear the limit</Button>}
        </div>
      ) : <p className="mt-1 text-base text-ink-600">{unit}: {saved ?? 'not set'}</p>}
      {err && dirty && <p className="mt-2 text-sm text-bad">{err}</p>}
    </li>
  );
}

/** The approved class societies (Q8). While the list is empty, the class line is checked by hand. */
function ClassSocieties({ lists, canEdit }: { lists: Lists; canEdit: boolean }) {
  const save = useSaveLists();
  const [text, setText] = useState('');
  const list = lists.classSocieties;
  const put = (next: string[], done: string) => save.mutate([{ ...lists, classSocieties: next }], {
    onSuccess: () => notify(done, { description: 'Open trades use the list at once.', undo: () => save.mutate([lists], { onError: notifyError }) }),
    onError: notifyError,
  });
  const name = text.trim();
  const dup = list.some((x) => x.toLowerCase() === name.toLowerCase());
  const add = () => { if (!name || dup) return; put([...list, name], `${name} added`); setText(''); };
  return (
    <Card>
      <CardHeader title="Approved class societies" meta={list.length ? `${list.length} on the list` : 'The list is empty'} />
      <div className="space-y-4 px-5 py-4">
        {list.length === 0 && <p className="text-base text-ink-600">While the list is empty, the class line of every vessel is checked by hand.</p>}
        {list.length > 0 && (
          <ul className="flex flex-wrap gap-2">
            {list.map((c) => (
              <li key={c} className="inline-flex items-center gap-1 rounded-md border border-line bg-surface-2 py-1 pl-3 pr-1 text-base">
                {c}{canEdit && <IconButton size="sm" icon="x" label={`Remove ${c}`} onClick={() => put(list.filter((x) => x !== c), `${c} removed`)} />}
              </li>
            ))}
          </ul>
        )}
        {canEdit && <div className="flex flex-wrap items-end gap-2">
          <label className="flex min-w-0 flex-1 basis-60 flex-col gap-1.5 text-sm font-medium text-ink-800">Add a class society
            <Input placeholder="For example Bureau Veritas" value={text} invalid={!!name && dup} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && add()} />
          </label>
          <Button icon="plus" busy={save.isPending} disabled={!name || dup} onClick={add}>Add</Button>
        </div>}
        {name && dup && <p className="text-sm text-bad">{name} is already on the list.</p>}
      </div>
    </Card>
  );
}

export default function RulesPage() {
  const rules = useRules();
  const lists = useLists();
  const { canEdit } = useAccess('admin');
  if (rules.isPending || lists.isPending) return <PageSkeleton />;
  if (rules.error || lists.error) return <ErrorState error={rules.error ?? lists.error} onRetry={() => { void rules.refetch(); void lists.refetch(); }} />;
  const limits = rules.data.filter((r) => r.limit !== undefined);
  return (
    <>
      <AdminHeader title="Vessel checks" description="What step 3 checks on a nominated vessel. A line that is flagged or checked by hand needs a reason before the vessel can be approved." />
      <div className="space-y-6">
        {!canEdit && <Callout tone="neutral" icon="lock">View only. An administrator changes the class societies and the limits.</Callout>}
        <Card>
          <CardHeader title="Checks in step 3" meta="Always on for every nominated vessel" />
          <ul className="divide-y divide-line">{CHECKS.map(([name, rule]) => (
            <li key={name} className="grid gap-1 px-5 py-3 sm:grid-cols-[11rem_1fr] sm:gap-4"><span className="font-medium text-ink-950">{name}</span><span className="text-ink-600">{rule}</span></li>
          ))}</ul>
        </Card>
        <ClassSocieties lists={lists.data} canEdit={canEdit} />
        {limits.length > 0 && <Card>
          <CardHeader title="Limits for reference" meta="Step 3 does not check these limits" />
          <ul className="divide-y divide-line">{limits.map((r) => <LimitRow key={r.id + String(r.limit)} rule={r} canEdit={canEdit} />)}</ul>
        </Card>}
      </div>
    </>
  );
}
