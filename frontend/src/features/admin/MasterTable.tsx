// Purpose: the list-and-edit screen used by every master (suppliers, banks, vessels, commodities,
// ports): search kept in the URL, sortable columns, a row opens a drawer with the detail and the
// edit form, and Add creates a new record. Saving goes through useSaveMaster.
// Inputs: column and field definitions from the master page. Output: the page element.
// Errors: load errors show a retry; save errors show a toast and keep the drawer open.
import { useMemo, useState, type ReactNode } from 'react';
import { useMasters, useSaveMaster } from '@/api';
import type { MasterKind, MasterRow } from '@/api/contract';
import type { Masters } from '@/api/types';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Empty, ErrorState, PageSkeleton } from '@/components/ui/display';
import { Drawer } from '@/components/ui/overlay';
import { Table, TBody, Td, Th, THead, Tr } from '@/components/ui/table';
import { notify, notifyError } from '@/components/ui/toast';
import { plural } from '@/lib/format';
import { cleanDraft, MasterForm, validateAll, type FieldDef } from './MasterForm';
import { AdminHeader, nextSort, SearchBox, sortRows, Toolbar, useUrlParam, type SortState } from './shared';

export interface Col<T> { key: string; label: string; render: (r: T) => ReactNode; sort?: (r: T) => string | number | null; num?: boolean; hideSm?: boolean }

export interface MasterTableProps<T> {
  kind: MasterKind; title: string; description: ReactNode; noun: string;
  columns: Col<T>[]; fields: (m: Masters) => FieldDef<T>[];
  rowKey: (r: T) => string; rowLabel: (r: T) => string; searchText: (r: T) => string;
  blank: () => T; isNew?: (r: T, rows: T[]) => boolean;
  /** Extra filter controls; return a predicate for the rows. */
  filter?: (m: Masters) => { control: ReactNode; test: (r: T) => boolean } | null;
  /** Read-only facts shown above the form in the drawer. */
  detail?: (r: T, m: Masters) => ReactNode;
  rowTone?: (r: T) => 'warn' | 'bad' | undefined;
}

export function MasterTable<T extends MasterRow>(p: MasterTableProps<T>) {
  const { data, isPending, error, refetch } = useMasters();
  const [q, setQ] = useUrlParam('q');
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

  if (isPending) return <PageSkeleton />;
  if (error) return <ErrorState error={error} onRetry={() => refetch()} />;

  return (
    <>
      <AdminHeader title={p.title} description={p.description}
        actions={<Button variant="primary" icon="plus" onClick={() => setOpen({ row: p.blank(), adding: true })}>Add {p.noun}</Button>} />
      <Card>
        <Toolbar count={`${rows.length} of ${plural(all.length, p.noun)}`}>
          <SearchBox value={q} onChange={setQ} label={`Search ${p.title.toLowerCase()}`} />
          {extra?.control}
        </Toolbar>
        {rows.length === 0 ? (
          <Empty title={`No ${p.noun} matches`} action={<Button onClick={() => setQ('')}>Clear search</Button>}>Try a shorter search or clear the filters.</Empty>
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
                    <Td key={c.key} label={c.label} num={c.num} strong={i === 0} className={c.hideSm ? 'max-lg:hidden' : undefined}>{c.render(r)}</Td>
                  ))}
                  <Td className="w-10 text-right max-md:hidden">
                    <button type="button" className="rounded-md px-2 py-1 text-sm font-medium text-brand-700 hover:bg-brand-50" aria-label={`Open ${p.rowLabel(r)}`}
                      onClick={(e) => { e.stopPropagation(); setOpen({ row: r, adding: false }); }}>Open</button>
                  </Td>
                </Tr>
              ))}
            </TBody>
          </Table>
        )}
      </Card>
      {data && open && <EditDrawer key={p.rowKey(open.row) + String(open.adding)} p={p} masters={data} row={open.row} adding={open.adding} all={all} onClose={() => setOpen(null)} />}
    </>
  );
}

function EditDrawer<T extends MasterRow>({ p, masters, row, adding, all, onClose }: { p: MasterTableProps<T>; masters: Masters; row: T; adding: boolean; all: T[]; onClose: () => void }) {
  const fields = p.fields(masters);
  const [draft, setDraft] = useState<Record<string, unknown>>({ ...(row as unknown as Record<string, unknown>) });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [open, setOpen] = useState(true);
  const save = useSaveMaster();

  const submit = () => {
    const errs = validateAll(fields, draft);
    const next = cleanDraft(fields, draft);
    if (adding && all.some((r) => p.rowKey(r).toLowerCase() === p.rowKey(next).toLowerCase())) errs[fields[0].key] = `A ${p.noun} with this ${fields[0].label.toLowerCase()} already exists.`;
    setErrors(errs);
    if (Object.keys(errs).length) return;
    save.mutate([p.kind, next], {
      onSuccess: () => { notify(adding ? `${p.rowLabel(next)} added` : `${p.rowLabel(next)} saved`, { description: 'The change is in the audit log.' }); setOpen(false); },
      onError: notifyError,
    });
  };

  return (
    <Drawer open={open} onOpenChange={(o) => { setOpen(o); if (!o) setTimeout(onClose, 300); }}
      title={adding ? `Add ${p.noun}` : p.rowLabel(row)}
      description={adding ? 'Fill in the details. Fields marked optional can be added later.' : 'Change the details and save. Every change is recorded in the audit log.'}
      footer={<><Button onClick={() => setOpen(false)}>Cancel</Button><Button variant="primary" icon="save" busy={save.isPending} onClick={submit}>{adding ? `Add ${p.noun}` : 'Save changes'}</Button></>}>
      {!adding && p.detail && <div className="mb-5">{p.detail(row, masters)}</div>}
      <MasterForm fields={fields} draft={draft} setDraft={(d) => { setDraft(d); if (Object.keys(errors).length) setErrors(validateAll(fields, d)); }} errors={errors} />
    </Drawer>
  );
}
