// Purpose: commodity master: code, HS code, origins and the quality standard each trade uses.
// Scope: list, search, add and edit through the shared master screen.
import type { Commodity } from '@/api/types';
import { Mono } from '@/components/ui/display';
import { MasterTable } from './MasterTable';
import { show } from '@/lib/format';

export default function CommoditiesPage() {
  return (
    <MasterTable<Commodity>
      kind="commodities" title="Commodities" noun="commodity"
      description="Commodities Emami imports, with the HS code and the quality standard that goes into the LC."
      rowKey={(r) => r.id} rowLabel={(r) => (r.code ? `${r.code}: ${r.name}` : r.name)} searchText={(r) => `${r.code} ${r.name} ${r.hs} ${r.origins}`}
      blank={() => ({ id: '', code: '', hs: '', name: '', origins: '', spec: '' })}
      columns={[
        { key: 'code', label: 'Code', render: (r) => show(r.code), sort: (r) => r.code },
        { key: 'name', label: 'Name', render: (r) => r.name, sort: (r) => r.name },
        { key: 'hs', label: 'HS code', render: (r) => (r.hs ? <Mono>{r.hs}</Mono> : show(r.hs)), sort: (r) => r.hs },
        { key: 'origins', label: 'Origins', render: (r) => show(r.origins), hideSm: true },
        { key: 'spec', label: 'Quality standard', render: (r) => show(r.spec) },
      ]}
      fields={() => [
        { key: 'id', label: 'System code', required: true, hint: 'Lower-case, for example cdsbo.', validate: (v) => (/^[a-z0-9-]+$/.test(String(v ?? '')) ? undefined : 'Use lower-case letters, digits and dashes only.') },
        { key: 'code', label: 'Code', required: true, hint: 'As written on the TC, for example CDSBO.' },
        { key: 'name', label: 'Name', required: true, wide: true },
        { key: 'hs', label: 'HS code', required: true, validate: (v) => (/^\d{6,8}$/.test(String(v ?? '')) ? undefined : 'An HS code has 6 to 8 digits.') },
        { key: 'spec', label: 'Quality standard', required: true },
        { key: 'origins', label: 'Origins', wide: true, hint: 'Countries, separated by commas.' },
      ]}
    />
  );
}
