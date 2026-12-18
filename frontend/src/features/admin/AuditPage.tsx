// Purpose: the audit log: every action in the system with who made it and when, and for an edit the
// old and the new value (S1-W05, S4-A08, S5-W05). Read-only.
// Inputs: audit entries. Output: a filtered table and an Excel export of exactly what is shown.
// Scope: filters are kept in the URL so a filtered view can be shared. No CSV or PDF export.
import { useState } from 'react';
import { Link } from 'react-router';
import { useAudit } from '@/api';
import { Card } from '@/components/ui/Card';
import { Button } from '@/components/ui/Button';
import { Empty, ErrorState, Mono, PageSkeleton } from '@/components/ui/display';
import { Select } from '@/components/ui/form';
import { Table, TBody, Td, Th, THead, Tr } from '@/components/ui/table';
import { when } from '@/lib/format';
import { useTradeNames } from '@/features/trades/TradeRef';
import { activeFilters, useExcelExport } from '@/features/mis/excel';
import { AdminHeader, SearchBox, Toolbar, useUrlParam } from './shared';

const ALL = 'all';
/** A value can be a whole clause text of 100 lines: it shows short, with the rest one click away. */
const LONG = 240;
function Value({ text }: { text?: string | null }) {
  const [all, setAll] = useState(false);
  if (!text) return <span className="text-ink-500">Empty</span>;
  const long = text.length > LONG || text.split('\n').length > 6;
  return (
    <div className="max-w-sm whitespace-pre-line break-words"><div className={long && !all ? 'line-clamp-5' : undefined}>{text}</div>
      {long && <button type="button" aria-expanded={all} onClick={() => setAll(!all)} className="mt-1 text-sm font-medium text-brand-700 hover:underline">{all ? 'Show less' : 'Show all'}</button>}</div>
  );
}
const isTrade = (ref: string) => /^T-\d+$/.test(ref);

export default function AuditPage() {
  const { data, isPending, error, refetch, allowed } = useAudit();
  const [q, setQ] = useUrlParam('q');
  const [who, setWho] = useUrlParam('who', ALL);
  const [ref, setRef] = useUrlParam('ref', ALL);
  const [edits, setEdits] = useUrlParam('edits', ALL);
  const excel = useExcelExport();
  const names = useTradeNames();
  if (!allowed) return (
    <>
      <AdminHeader title="Audit log" />
      <Card><Empty icon="lock" title="The audit log is for the Audit team and administrators">Each trade's own history is on its Timeline tab.</Empty></Card>
    </>
  );
  if (isPending) return <PageSkeleton />;
  if (error) return <ErrorState error={error} onRetry={() => refetch()} />;

  const people = [...new Set(data.map((e) => e.who))].sort();
  const refs = [...new Set(data.map((e) => (isTrade(e.ref) ? 'Trades' : e.ref)))].sort();
  const needle = q.trim().toLowerCase();
  const rows = data.filter((e) => (who === ALL || e.who === who)
    && (ref === ALL || (ref === 'Trades' ? isTrade(e.ref) : e.ref === ref))
    && (edits === ALL || !!e.field)
    && (!needle || `${e.what} ${e.ref} ${e.who} ${e.field ?? ''} ${e.from ?? ''} ${e.to ?? ''}`.toLowerCase().includes(needle)));
  const filtered = rows.length !== data.length;
  // The value columns show only when an entry in view carries an old and a new value.
  const values = rows.some((e) => e.field);

  return (
    <>
      <AdminHeader title="Audit log" description="Every action in the system, with who did it and when. For a change to a value, the old and the new value are shown. Entries cannot be edited or deleted."
        actions={<Button icon="excel" busy={excel.busyView === 'audit'} disabled={!rows.length} onClick={() => excel.run('audit', activeFilters({ q, who, ref, edits }), rows.length)}>Export to Excel</Button>} />
      <Card>
        <Toolbar count={`${rows.length} of ${data.length} entries`}>
          <SearchBox value={q} onChange={setQ} label="Search the log" />
          <div className="w-full sm:w-48"><Select label="Person" value={who} onChange={setWho} options={[{ value: ALL, label: 'Everyone' }, ...people.map((p) => ({ value: p, label: p }))]} /></div>
          <div className="w-full sm:w-40"><Select label="Area" value={ref} onChange={setRef} options={[{ value: ALL, label: 'All areas' }, ...refs.map((r) => ({ value: r, label: r }))]} /></div>
          <div className="w-full sm:w-48"><Select label="Kind of entry" value={edits} onChange={setEdits} options={[{ value: ALL, label: 'All entries' }, { value: 'edits', label: 'Changes to values only' }]} /></div>
          {filtered && <Button variant="ghost" size="sm" onClick={() => { setQ(''); setWho(ALL); setRef(ALL); setEdits(ALL); }}>Clear filters</Button>}
        </Toolbar>
        {data.length === 0 ? <Empty icon="history" title="No entries yet">Every change a user makes is recorded here.</Empty>
        : rows.length === 0 ? <Empty title="No entries match">Try another person or area, or clear the search.</Empty> : (
          <Table label="Audit log">
            <THead><Th className="w-44">Time</Th><Th className="w-44">Who</Th><Th>What</Th>{values && <><Th>Field</Th><Th>Old value</Th><Th>New value</Th></>}<Th className="w-40">Reference</Th></THead>
            <TBody>
              {rows.map((e, i) => (
                <Tr key={i}>
                  <Td label="Time" className="num whitespace-nowrap text-ink-600">{when(e.t)}</Td>
                  <Td label="Who" strong>{e.who}</Td>
                  <Td label="What">{e.what}</Td>
                  {values && <>
                  <Td label="Field">{e.field ?? <span className="sr-only">None</span>}</Td>
                  <Td label="Old value">{e.field ? <Value text={e.from} /> : <span className="sr-only">None</span>}</Td>
                  <Td label="New value">{e.field ? <Value text={e.to} /> : <span className="sr-only">None</span>}</Td>
                  </>}
                  <Td label="Reference" className="whitespace-nowrap">{isTrade(e.ref) ? <Link to={`/trades/${e.ref}/6`} className="font-medium text-brand-700 hover:underline"><Mono>{e.ref}</Mono></Link> : e.ref}{isTrade(e.ref) && names.tc(e.ref) && <span className="block max-w-[11rem] truncate text-sm text-ink-500" title={names.tc(e.ref)}>{names.tc(e.ref)}</span>}</Td>
                </Tr>
              ))}
            </TBody>
          </Table>
        )}
      </Card>
    </>
  );
}
