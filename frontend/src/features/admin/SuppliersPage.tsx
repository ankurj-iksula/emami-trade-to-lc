// Purpose: supplier master. Each supplier carries its LC type, its allowed issuing banks and two
// clause lists: documents required, which fill field 46A, and additional conditions, which fill
// field 47A of every LC draft for that supplier (S5-D10, Q-S5-A05-2). The joined list (clauses) is
// kept for older readers. LC drafts cannot be made for a supplier with neither list (Q-S5-F22-1).
// Scope: list, search, filter by status, add and edit. Saving goes through the masters API.
import { byRef } from '@/api/domain';
import { useMasters } from '@/api';
import type { Supplier } from '@/api/types';
import { supplierClauses } from '@/api/rules/lc';
import { Badge, Callout } from '@/components/ui/display';
import { Segmented } from '@/components/ui/form';
import { plural, show } from '@/lib/format';
import { MasterTable } from './MasterTable';
import { useUrlParam } from './shared';

const count = (list: string[]) => (list.length ? list.length : <span className="text-warn">None</span>);

export default function SuppliersPage() {
  const [status, setStatus] = useUrlParam('status', 'all');
  const banks = useMasters().data?.banks;
  const bankName = (id: string) => byRef(banks ?? [], id)?.short ?? id.toUpperCase();
  return (
    <MasterTable<Supplier>
      kind="suppliers" title="Suppliers" noun="supplier"
      description="The LC type, issuing banks and standard clauses for each supplier. The documents required fill field 46A and the additional conditions fill field 47A of every new LC draft for the supplier."
      rowKey={(r) => r.id} rowLabel={(r) => r.name} searchText={(r) => `${r.name} ${r.short} ${r.country}`}
      blank={() => ({ id: 'new', name: '', short: '', country: '', address: '', banks: [], lcType: '', trades: 0, status: 'Draft', clauses: [], documents: [], conditions: [] })}
      toForm={(r) => { const c = supplierClauses(r); return { ...r, documents: c.docs, conditions: c.conditions }; }}
      fromForm={(r) => ({ ...r, clauses: [...r.documents, ...r.conditions] })}
      filter={(m) => ({
        control: <Segmented label="Supplier status" value={status} onChange={setStatus} options={[
          { value: 'all', label: 'All', count: m.suppliers.length },
          { value: 'Active', label: 'Active', count: m.suppliers.filter((s) => s.status === 'Active').length },
          { value: 'Draft', label: 'Draft', count: m.suppliers.filter((s) => s.status === 'Draft').length }]} />,
        test: (r) => status === 'all' || r.status === status,
      })}
      columns={[
        { key: 'name', label: 'Supplier', render: (r) => <span>{r.name}{!r.name.startsWith(r.short) && <span className="block text-sm font-normal text-ink-500">{r.short}</span>}</span>, sort: (r) => r.name },
        { key: 'country', label: 'Country', render: (r) => show(r.country), sort: (r) => r.country, hideSm: true },
        { key: 'lc', label: 'LC type', render: (r) => r.lcType || <span className="text-ink-500">Not recorded</span>, sort: (r) => r.lcType },
        { key: 'banks', label: 'Issuing banks', render: (r) => show(r.banks.map(bankName).join(', ')) },
        { key: 'documents', label: 'Documents (46A)', num: true, hideSm: true, sort: (r) => supplierClauses(r).docs.length, render: (r) => count(supplierClauses(r).docs) },
        { key: 'conditions', label: 'Conditions (47A)', num: true, hideSm: true, sort: (r) => supplierClauses(r).conditions.length, render: (r) => count(supplierClauses(r).conditions) },
        { key: 'trades', label: 'Trades', num: true, render: (r) => r.trades, sort: (r) => r.trades },
        { key: 'status', label: 'Status', render: (r) => (r.status === 'Active' ? 'Active' : <Badge>Draft</Badge>), sort: (r) => r.status },
      ]}
      detail={(r) => {
        const c = supplierClauses(r);
        return (
          <div className="space-y-3">
            <p className="text-base text-ink-600">
              {plural(r.trades, 'trade')} so far. {r.status === 'Draft' ? 'A new trade is not linked to a draft supplier. Make it Active first.' : 'Active: a new trade is linked to this supplier when the seller name matches.'}
            </p>
            {!c.docs.length ? <Callout tone="warn">No documents required (46A) yet. LC drafts cannot be made for this supplier until they are added.</Callout>
              : !c.conditions.length && <Callout tone="warn">No additional conditions (47A) yet. Field 47A is empty on every new LC draft, and a draft cannot be submitted without it.</Callout>}
          </div>
        );
      }}
      fields={(m) => [
        { key: 'name', label: 'Legal name', required: true, wide: true },
        { key: 'short', label: 'Short name', required: true },
        { key: 'country', label: 'Country', required: true },
        { key: 'address', label: 'Address', kind: 'textarea', validate: (v) => (String(v ?? '').length > 400 ? 'Please use at most 400 characters.' : undefined), hint: 'For reference. The beneficiary in field 59 comes from the contract.' },
        { key: 'lcType', label: 'LC type', required: true, hint: 'For reference, for example Usance 180 days BL or Sight. The LC tenor comes from the bank quote.' },
        { key: 'status', label: 'Status', kind: 'select', options: [{ value: 'Active', label: 'Active' }, { value: 'Draft', label: 'Draft' }] },
        { key: 'banks', label: 'Issuing banks', kind: 'multi', required: true, hint: 'The usual banks for this supplier, for reference. Step 4 can use any active bank.', none: 'No banks yet. Add them in Admin, Banks and templates first.',
          options: m.banks.filter((b) => b.role === 'Issuing').map((b) => ({ value: b.id, label: b.short })) },
        { key: 'documents', label: '46A Documents required', kind: 'lines', hint: 'One document per line, for example "Certificate of origin issued by the chamber of commerce". Fills field 46A of every new LC draft.' },
        { key: 'conditions', label: '47A Additional conditions', kind: 'lines', hint: 'One condition per line, for example "Tank cleanliness clause". Fills field 47A of every new LC draft.' },
      ]}
    />
  );
}
