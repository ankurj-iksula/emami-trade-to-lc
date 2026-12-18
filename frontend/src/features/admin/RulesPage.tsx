// Purpose: the vessel checks used in step 3 and the approved class society list. The four checks are
// IMO number, capacity, insurance and class. Vessel age and demurrage rate are settings whose limit
// starts empty; while a limit is empty the line reads "Check by hand". An admin can switch a check
// off, set or clear a limit, and keep the class society list. Open trades use the new values at once.
// Scope: BRD S3-F02 to S3-F07; defaults Q7, Q8, Q-S3-F03-1, Q-S3-F04-1.
// Errors: limits are checked before saving (a whole number above 0); server errors show a toast.
import { useState } from 'react';
import { useAccess, useLists, useRules, useSaveLists, useSaveRule } from '@/api';
import { ruleText } from '@/api/rules/vessel';
import type { Lists, Rule } from '@/api/types';
import { Button, IconButton } from '@/components/ui/Button';
import { Card, CardHeader } from '@/components/ui/Card';
import { Badge, Callout, ErrorState, PageSkeleton } from '@/components/ui/display';
import { Input, Switch } from '@/components/ui/form';
import { notify, notifyError } from '@/components/ui/toast';
import { cn } from '@/lib/cn';
import { AdminHeader } from './shared';

const UNIT: Record<string, string> = { age: 'Limit (years)', demurrage: 'Limit (USD per day)' };
const hasLimit = (r: Rule) => r.limit !== undefined;

function limitError(r: Rule) {
  if (r.limit == null) return undefined;
  if (!Number.isInteger(r.limit) || r.limit < 1) return 'Enter a whole number above 0, or leave it empty to check by hand.';
  if (r.max != null && (!Number.isInteger(r.max) || r.max <= r.limit)) return 'The upper limit must be a whole number above the first limit.';
  return undefined;
}

function RuleRow({ rule, canEdit }: { rule: Rule; canEdit: boolean }) {
  const [draft, setDraft] = useState(rule);
  const save = useSaveRule();
  const dirty = draft.limit !== rule.limit || draft.max !== rule.max;
  const err = limitError(draft);

  const commit = (next: Rule, prev: Rule) => save.mutate([next], {
    onSuccess: () => notify(`${next.name}: ${next.on ? 'saved' : 'switched off'}`, {
      description: 'Open trades use this check at once.',
      undo: () => { setDraft(prev); save.mutate([prev], { onError: notifyError }); },
    }),
    onError: (e) => { setDraft(prev); notifyError(e); },
  });

  return (
    <li className={cn('grid gap-3 px-5 py-4 md:grid-cols-[auto_1fr] md:items-start', !draft.on && 'bg-surface-2')}>
      <div className="pt-0.5">
        <Switch disabled={!canEdit} checked={draft.on} label={<span className="sr-only">{draft.on ? 'Switch off' : 'Switch on'} {rule.name}</span>}
          onChange={(on) => { const next = { ...draft, on }; setDraft(next); commit(next, draft); }} />
      </div>
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-2">
          <h3 className={cn('text-md font-semibold', !draft.on && 'text-ink-500')}>{rule.name}</h3>
          {!draft.on && <Badge tone="warn">Off: not checked</Badge>}
          {draft.on && hasLimit(rule) && rule.limit == null && <Badge tone="neutral">Check by hand</Badge>}
        </div>
        <p className="mt-1 text-base text-ink-600">{ruleText(draft.limit != null && Number.isNaN(draft.limit) ? { ...draft, limit: null } : draft)}</p>
        {hasLimit(rule) && canEdit && (
          <div className="mt-3 flex flex-wrap items-end gap-3">
            <label className="flex flex-col gap-1.5 text-sm font-medium text-ink-800">{UNIT[rule.id] ?? 'Limit'}
              <Input type="number" inputMode="numeric" className="num w-32" placeholder="Not set" value={draft.limit == null || Number.isNaN(draft.limit) ? '' : String(draft.limit)} invalid={!!err}
                onChange={(e) => setDraft({ ...draft, limit: e.target.value === '' ? null : Number(e.target.value) })} />
            </label>
            {dirty && <>
              <Button size="sm" variant="ghost" onClick={() => setDraft(rule)}>Discard</Button>
              <Button variant="primary" size="sm" icon="save" busy={save.isPending} disabled={!!err} onClick={() => commit(draft, rule)}>Save limit</Button>
            </>}
            {!dirty && rule.limit != null && <Button size="sm" variant="ghost" onClick={() => { const next = { ...draft, limit: null }; setDraft(next); commit(next, rule); }}>Clear the limit</Button>}
          </div>
        )}
        {hasLimit(rule) && !canEdit && <p className="mt-2 text-sm text-ink-600">{UNIT[rule.id] ?? 'Limit'}: {rule.limit ?? 'not set'}</p>}
        {err && dirty && <p className="mt-2 text-sm text-bad">{err}</p>}
      </div>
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
  const data = rules.data;
  const off = data.filter((r) => !r.on).length;
  return (
    <>
      <AdminHeader title="Vessel checks" description="The checks a nominated vessel goes through in step 3. A line that is flagged or checked by hand needs a reason before the vessel can be approved." />
      <div className="space-y-6">
        {!canEdit && <Callout tone="neutral" icon="lock">View only. An administrator changes the vessel checks.</Callout>}
        {off > 0 && <Callout tone="warn" title={`${off} ${off === 1 ? 'check is' : 'checks are'} switched off`}>Vessels are not checked on these lines. Each change is recorded in the audit log.</Callout>}
        <Card>
          <CardHeader title="Checks" meta={`${data.length - off} of ${data.length} on`} />
          <ul className="divide-y divide-line">{data.map((r) => <RuleRow key={r.id + String(r.on) + String(r.limit) + String(r.max)} rule={r} canEdit={canEdit} />)}</ul>
        </Card>
        <ClassSocieties lists={lists.data} canEdit={canEdit} />
      </div>
    </>
  );
}
