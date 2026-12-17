// Purpose: supplier master. Each supplier carries its LC type, its allowed issuing banks and the
// standard clauses that fill fields 46A (documents required) and 47A (additional conditions) of
// every LC draft for that supplier (S5-D10, Q-S5-A05-2). LC drafts cannot be made for a supplier
// with no standard clauses (Q-S5-F22-1). A clause line that starts with 46A goes into 46A; every
// other line goes into 47A.
// Scope: list, search, filter by status, add and edit. Saving goes through the masters API.
import { useMasters } from '@/api';
import type { Supplier } from '@/api/types';
import { splitClauses } from '@/api/rules/lc';
import { Badge } from '@/components/ui/display';
import { Segmented } from '@/components/ui/form';
import { plural, show } from '@/lib/format';
import { MasterTable } from './MasterTable';
import { useUrlParam } from './shared';

export default function SuppliersPage() {
  const [status, setStatus] = useUrlParam('status', 'all');
  const banks = useMasters().data?.banks;
  const bankName = (id: string) => banks?.find((b) => b.id === id)?.short ?? id.toUpperCase();
  return (
    <MasterTable<Supplier>
      kind="suppliers" title="Suppliers" noun="supplier"
      description="The LC type, issuing banks and standard clauses for each supplier. The clauses fill fields 46A and 47A of every new LC draft for the supplier."
      rowKey={(r) => r.id} rowLabel={(r) => r.name} searchText={(r) => `${r.name} ${r.short} ${r.country}`}
      blank={() => ({ id: '', name: '', short: '', country: '', banks: [], lcType: '', trades: 0, status: 'Draft', clauses: [] })}
      rowTone={(r) => (r.status === 'Draft' || !r.clauses.some((c) => c.trim()) ? 'warn' : undefined)}
      filter={(m) => ({
        control: <Segmented label="Supplier status" value={status} onChange={setStatus} options={[
          { value: 'all', label: 'All', count: m.suppliers.length },
          { value: 'Active', label: 'Active', count: m.suppliers.filter((s) => s.status === 'Active').length },
          { value: 'Draft', label: 'Draft', count: m.suppliers.filter((s) => s.status === 'Draft').length }]} />,
        test: (r) => status === 'all' || r.status === status,
      })}
      columns={[
        { key: 'name', label: 'Supplier', render: (r) => <span>{r.name}<span className="block text-sm font-normal text-ink-500">{r.short}</span></span>, sort: (r) => r.name },
        { key: 'country', label: 'Country', render: (r) => show(r.country), sort: (r) => r.country, hideSm: true },
        { key: 'lc', label: 'LC type', render: (r) => r.lcType || <span className="text-ink-500">Not recorded</span>, sort: (r) => r.lcType },
        { key: 'banks', label: 'Issuing banks', render: (r) => <span className="flex flex-wrap gap-1">{r.banks.map((b) => <Badge key={b}>{bankName(b)}</Badge>)}</span> },
        { key: 'clauses', label: 'Standard clauses', render: (r) => (r.clauses.some((c) => c.trim()) ? <span className="num">{r.clauses.filter((c) => c.trim()).length}</span> : <Badge tone="warn">None</Badge>), sort: (r) => r.clauses.length, hideSm: true },
        { key: 'trades', label: 'Trades', num: true, render: (r) => r.trades, sort: (r) => r.trades },
        { key: 'status', label: 'Status', render: (r) => <Badge tone={r.status === 'Active' ? 'ok' : 'warn'}>{r.status}</Badge>, sort: (r) => r.status },
      ]}
      detail={(r) => {
        const c = splitClauses(r.clauses);
        return (
          <div className="space-y-3">
            <p className="rounded-md border border-line bg-surface-2 px-3 py-2 text-base text-ink-600">
              {plural(r.trades, 'trade')} so far. {r.status === 'Draft' ? 'Draft suppliers cannot be picked on a new trade until they are made Active.' : 'Active: can be picked on a new trade.'}
            </p>
            {!c.docs.length && !c.conditions.length
              ? <p className="rounded-md border border-warn-line bg-warn-soft px-3 py-2 text-base text-ink-800">No standard clauses yet. LC drafts cannot be made for this supplier until they are added.</p>
              : (
                <div className="grid gap-3 sm:grid-cols-2">
                  {([['46A Documents required', c.docs], ['47A Additional conditions', c.conditions]] as const).map(([title, list]) => (
                    <div key={title} className="rounded-md border border-line px-3 py-2">
                      <div className="text-sm font-medium text-ink-800">{title}</div>
                      {list.length ? <ol className="mt-1 list-decimal space-y-0.5 pl-5 text-sm text-ink-600">{list.map((x, i) => <li key={i}>{x}</li>)}</ol>
                        : <p className="mt-1 text-sm text-ink-500">None. The LC draft shows this field as to fill.</p>}
                    </div>
                  ))}
                </div>
              )}
          </div>
        );
      }}
      fields={(m) => [
        { key: 'id', label: 'Code', required: true, hint: 'Short lower-case code used in the system, for example adm.', validate: (v) => (/^[a-z0-9-]+$/.test(String(v ?? '')) ? undefined : 'Use lower-case letters, digits and dashes only.') },
        { key: 'short', label: 'Short name', required: true },
        { key: 'name', label: 'Legal name', required: true, wide: true },
        { key: 'country', label: 'Country', required: true },
        { key: 'lcType', label: 'LC type', required: true, hint: 'For example Usance 180 days BL or Sight.' },
        { key: 'status', label: 'Status', kind: 'select', options: [{ value: 'Active', label: 'Active' }, { value: 'Draft', label: 'Draft' }] },
        { key: 'banks', label: 'Issuing banks', kind: 'multi', required: true, hint: 'Banks that may issue LCs for this supplier.',
          options: m.banks.filter((b) => b.role === 'Issuing').map((b) => ({ value: b.id, label: b.short })) },
        { key: 'clauses', label: 'Standard clauses', kind: 'lines', hint: 'One clause per line. Start a line with 46A for a document required, for example "46A Certificate of origin". Every other line goes into 47A, additional conditions.' },
      ]}
    />
  );
}
