// Purpose: commodity master: name, HS code, origins and quality standard. In step 1 the user chooses
// one of these records for the trade, and MIS filters by it. Nothing from here goes into the LC.
// Scope: list, search, add and edit through the shared master screen.
import type { Commodity } from '@/api/types';
import { Mono } from '@/components/ui/display';
import { MasterTable } from './MasterTable';
import { show } from '@/lib/format';

export default function CommoditiesPage() {
  return (
    <MasterTable<Commodity>
      kind="commodities" title="Commodities" noun="commodity"
      description="The commodities Emami imports. In step 1 the user chooses one of these before the trade can be confirmed, and MIS filters by it. The HS code, origins and quality standard are for reference."
      rowKey={(r) => r.id} rowLabel={(r) => (r.code ? `${r.code}: ${r.name}` : r.name)} searchText={(r) => `${r.code} ${r.name} ${r.hs} ${r.origins}`}
      blank={() => ({ id: 'new', code: '', hs: '', name: '', origins: '', spec: '' })}
      columns={[
        { key: 'code', field: 'name', label: 'Commodity', render: (r) => (r.code ? <span>{r.code}<span className="block text-sm font-normal text-ink-500">{r.name}</span></span> : r.name), sort: (r) => r.code || r.name },
        { key: 'hs', label: 'HS code', render: (r) => (r.hs ? <Mono>{r.hs}</Mono> : show(r.hs)), sort: (r) => r.hs },
        { key: 'origins', label: 'Origins', render: (r) => show(r.origins), hideSm: true },
        { key: 'spec', label: 'Quality standard', render: (r) => show(r.spec) },
      ]}
      fields={() => [
        { key: 'name', label: 'Name', required: true, wide: true },
        { key: 'code', label: 'Code', required: true, hint: 'As written on the TC, for example CDSBO.' },
        { key: 'hs', label: 'HS code', required: true, validate: (v) => (/^\d{6,8}$/.test(String(v ?? '')) ? undefined : 'An HS code has 6 to 8 digits.') },
        { key: 'spec', label: 'Quality standard', required: true },
        { key: 'origins', label: 'Origins', hint: 'Countries, separated by commas.' },
      ]}
    />
  );
}
