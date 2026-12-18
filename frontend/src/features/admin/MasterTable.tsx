// Purpose: the list-and-edit screen used by every master (suppliers, banks, vessels, commodities,
// ports): search kept in the URL, sortable columns, a row opens a drawer with the detail and the
// edit form, and Add creates a new record. Saving goes through useSaveMaster.
// Inputs: column and field definitions from the master page. Output: the page element.
// Errors: load errors show a retry; save errors show a toast and keep the drawer open.
import { useMemo, useState, type ReactNode } from 'react';
import { useSearchParams } from 'react-router';
import { useAccess, useMasters, useSaveMaster } from '@/api';
import type { MasterKind, MasterRow } from '@/api/contract';
import type { Masters } from '@/api/types';
import { Button, IconButton } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Callout, Empty, ErrorState, PageSkeleton } from '@/components/ui/display';
import { Drawer } from '@/components/ui/overlay';
import { Table, TBody, Td, Th, THead, Tr } from '@/components/ui/table';
import { notify, notifyError } from '@/components/ui/toast';
import { NR, plural } from '@/lib/format';
import { cleanDraft, MasterForm, MasterView, validateAll, type FieldDef } from './MasterForm';
import { AdminGate, AdminHeader, nextSort, SearchBox, sortRows, Toolbar, useUrlParam, type SortState } from './shared';
import { isStored } from './stored';

/** field: the stored field a column shows, when its key is not the field's name. */
export interface Col<T> { key: string; field?: string; label: string; render: (r: T) => ReactNode; sort?: (r: T) => string | number | null; num?: boolean; hideSm?: boolean }

/** A value that is not recorded reads grey in every column. */
const muted = (v: ReactNode) => (v === NR ? <span className="text-ink-500">{v}</span> : v);

export interface MasterTableProps<T> {
  kind: MasterKind; title: string; description: ReactNode; noun: string;
  columns: Col<T>[]; fields: (m: Masters) => FieldDef<T>[];
  rowKey: (r: T) => string; rowLabel: (r: T) => string; searchText: (r: T) => string;
  /** An empty record. Its id is 'new': the server gives the real id on save. */
  blank: () => T; isNew?: (r: T, rows: T[]) => boolean;
  /** Extra filter controls; return a predicate for the rows. */
  filter?: (m: Masters) => { control: ReactNode; test: (r: T) => boolean } | null;
  /** Read-only facts shown above the form in the drawer. */
  detail?: (r: T, m: Masters) => ReactNode;
  rowTone?: (r: T) => 'warn' | 'bad' | undefined;
  /** Turns a stored row into the form's values, for nested values the form edits as flat fields. */
  toForm?: (r: T) => T;
  /** Turns the cleaned form values back into the row that is saved. */
  fromForm?: (r: T) => T;
}

export function MasterTable<T extends MasterRow>(p: MasterTableProps<T>) {
  // Fields the server does not store are left out.
  const kept: MasterTableProps<T> = { ...p, columns: p.columns.filter((c) => isStored(p.kind, c.field ?? c.key)), fields: (m) => p.fields(m).filter((f) => isStored(p.kind, f.key)) };
  return <AdminGate title={p.title}><MasterList p={kept} /></AdminGate>;
}

function MasterList<T extends MasterRow>({ p }: { p: MasterTableProps<T> }) {
  const { data, isPending, error, refetch } = useMasters();
  const { canEdit } = useAccess('admin');
  const nouns = p.noun.endsWith('y') ? `${p.noun.slice(0, -1)}ies` : `${p.noun}s`;
  const [q, setQ] = useUrlParam('q');
  const [, setParams] = useSearchParams();
  const [sort, setSort] = useState<SortState>(null);
  const [open, setOpen] = useState<{ row: T; adding: boolean } | null>(null);

  const all = (data?.[p.kind] ?? []) as T[];
  const extra = data && p.filter ? p.filter(data) : null;
  const rows = useMemo(() => {
    const needle = q.trim().toLowerCase();
    const list = all.filter((r) => (!needle || p.searchText(r).toLowerCase().includes(needle)) && (!extra || extra.test(r)));
    const col = (k: string) => p.columns.find((c) => c.key === k);
    return sortRows(list, sort, (r, k) => col(k)?.sort?.(r) ?? '');
  }, [all, q, sort, extra, p]);

  const add = canEdit ? <Button variant="primary" icon="plus" onClick={() => setOpen({ row: p.blank(), adding: true })}>Add {p.noun}</Button> : undefined;

  if (isPending) return <PageSkeleton />;
  if (error) return <ErrorState error={error} onRetry={() => refetch()} />;

  return (
    <>
      <AdminHeader title={p.title} description={p.description}
        actions={all.length > 0 ? add : undefined} />
      <Card>
        {all.length > 0 && <Toolbar count={`${rows.length} of ${plural(all.length, p.noun, nouns)}`}>
          <SearchBox value={q} onChange={setQ} label={`Search ${nouns}`} />
          {extra?.control}
        </Toolbar>}
        {all.length === 0 ? (
          <Empty icon="register" title={`No ${nouns} yet`} action={add}>{canEdit ? `Add the first ${p.noun} here. It then shows in this list.` : `${nouns[0].toUpperCase()}${nouns.slice(1)} show here after an administrator adds them.`}</Empty>
        ) : rows.length === 0 ? (
          <Empty title={`No ${p.noun} matches`} action={<Button onClick={() => setParams({}, { replace: true })}>Clear search</Button>}>Try a shorter search or clear the filters.</Empty>
        ) : (
          <Table label={p.title}>
            <THead>
              {p.columns.map((c) => (
                <Th key={c.key} num={c.num} className={c.hideSm ? 'max-lg:hidden' : undefined}
                  sort={sort?.key === c.key ? sort.dir : null} onSort={c.sort ? () => setSort(nextSort(sort, c.key)) : undefined}>{c.label}</Th>
              ))}
              <Th><span className="sr-only">Open</span></Th>
            </THead>
            <TBody>
              {rows.map((r) => (
                <Tr key={p.rowKey(r)} tone={p.rowTone?.(r)} onClick={() => setOpen({ row: r, adding: false })}>
                  {p.columns.map((c, i) => (
                    <Td key={c.key} label={c.label} num={c.num} strong={i === 0} className={c.hideSm ? 'max-lg:hidden' : undefined}>{muted(c.render(r))}</Td>
                  ))}
                  <Td className="w-10 text-right max-md:hidden">
                    <IconButton size="sm" icon="chevron" label={`Open ${p.rowLabel(r)}`} onClick={(e) => { e.stopPropagation(); setOpen({ row: r, adding: false }); }} />
                  </Td>
                </Tr>
              ))}
            </TBody>
          </Table>
        )}
      </Card>
      {data && open && <EditDrawer key={p.rowKey(open.row) + String(open.adding)} p={p} masters={data} row={open.row} adding={open.adding} all={all} canEdit={canEdit} onClose={() => setOpen(null)} />}
    </>
  );
}

function EditDrawer<T extends MasterRow>({ p, masters, row, adding, all, canEdit, onClose }: { p: MasterTableProps<T>; masters: Masters; row: T; adding: boolean; all: T[]; canEdit: boolean; onClose: () => void }) {
  const fields = p.fields(masters);
  const [draft, setDraft] = useState<Record<string, unknown>>({ ...((p.toForm ? p.toForm(row) : row) as unknown as Record<string, unknown>) });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [open, setOpen] = useState(true);
  const save = useSaveMaster();
  /** Every way out uses this: the drawer slides away, then the list forgets the record, so it can be opened again. */
  const close = () => { setOpen(false); setTimeout(onClose, 300); };

  const submit = () => {
    const errs = validateAll(fields, draft);
    const clean = cleanDraft(fields, draft);
    const next = p.fromForm ? p.fromForm(clean) : clean;
    // Vessels are known by their IMO number. Every other record gets its id when it is saved, so its name must be new.
    const ident = (r: T) => (p.kind === 'vessels' ? p.rowKey(r) : r.name).trim().toLowerCase();
    const idField = fields.find((f) => f.key === (p.kind === 'vessels' ? 'imo' : 'name')) ?? fields[0];
    if (adding && !errs[idField.key] && all.some((r) => ident(r) === ident(next))) errs[idField.key] = `A ${p.noun} with this ${p.kind === 'vessels' ? 'IMO number' : 'name'} already exists.`;
    setErrors(errs);
    if (Object.keys(errs).length) return;
    save.mutate([p.kind, next], {
      onSuccess: () => { notify(adding ? `${p.rowLabel(next)} added` : `${p.rowLabel(next)} saved`, { description: 'The change is in the audit log.' }); close(); },
      onError: notifyError,
    });
  };

  return (
    <Drawer open={open} onOpenChange={(o) => { if (!o) close(); }}
      title={adding ? `Add ${p.noun}` : p.rowLabel(row)}
      description={adding ? 'Fill in the details. Fields marked optional can be added later.' : canEdit ? 'Change the details and save. Every change is recorded in the audit log.' : undefined}
      footer={canEdit
        ? <><Button onClick={close}>Cancel</Button><Button variant="primary" icon="save" busy={save.isPending} onClick={submit}>{adding ? `Add ${p.noun}` : 'Save changes'}</Button></>
        : <Button onClick={close}>Close</Button>}>
      {!canEdit && <div className="mb-5"><Callout tone="neutral" icon="lock">View only. An administrator changes master data.</Callout></div>}
      {!adding && p.detail && <div className="mb-6">{p.detail(row, masters)}</div>}
      {canEdit
        ? <MasterForm fields={fields} draft={draft} setDraft={(d) => { setDraft(d); if (Object.keys(errors).length) setErrors(validateAll(fields, d)); }} errors={errors} />
        : <MasterView fields={fields} draft={draft} />}
    </Drawer>
  );
}
