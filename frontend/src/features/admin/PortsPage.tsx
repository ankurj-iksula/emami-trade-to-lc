// Purpose: port master. Step 3 compares the discharge port of a nomination with this list: the user
// matches the port to a record here, and its name and code go with the vessel. The draft is not checked.
// Scope: list, search, filter by load or discharge, add and edit.
import type { Port } from '@/api/types';
import { Badge } from '@/components/ui/display';
import { Segmented } from '@/components/ui/form';
import { MasterTable } from './MasterTable';
import { useUrlParam } from './shared';
import { NR, show } from '@/lib/format';

export default function PortsPage() {
  const [type, setType] = useUrlParam('type', 'all');
  return (
    <MasterTable<Port>
      kind="ports" title="Ports" noun="port"
      description="Load and discharge ports. In step 3 the user matches the discharge port of each vessel to a port on this list. The maximum draft is for reference and is not checked."
      rowKey={(r) => r.id} rowLabel={(r) => r.name} searchText={(r) => `${r.name} ${r.code} ${r.country}`}
      blank={() => ({ id: 'new', name: '', code: '', country: '', type: 'Discharge', draft: NaN, isps: true })}
      filter={(m) => ({
        control: <Segmented label="Port type" value={type} onChange={setType} options={[
          { value: 'all', label: 'All', count: m.ports.length },
          { value: 'Load', label: 'Load', count: m.ports.filter((p) => p.type !== 'Discharge').length },
          { value: 'Discharge', label: 'Discharge', count: m.ports.filter((p) => p.type !== 'Load').length }]} />,
        test: (r) => type === 'all' || r.type === type || r.type === 'Load and discharge',
      })}
      columns={[
        { key: 'name', label: 'Port', render: (r) => r.name, sort: (r) => r.name },
        { key: 'code', label: 'Port code', render: (r) => show(r.code || null), sort: (r) => r.code },
        { key: 'country', label: 'Country', render: (r) => show(r.country), sort: (r) => r.country },
        { key: 'type', label: 'Type', render: (r) => r.type, sort: (r) => r.type },
        { key: 'draft', label: 'Max draft (m)', num: true, render: (r) => show(r.draft, (d) => d.toFixed(1)), sort: (r) => r.draft },
        { key: 'isps', label: 'ISPS', render: (r) => (r.isps == null ? <span className="text-ink-500">{NR}</span> : r.isps ? 'Compliant' : <Badge tone="warn">Not compliant</Badge>) },
      ]}
      fields={() => [
        { key: 'name', label: 'Port name', required: true },
        { key: 'code', label: 'Port code', hint: 'For example INIXY. Leave it empty when there is none.', validate: (v) => (String(v ?? '').trim().length > 10 ? 'A port code has at most 10 characters.' : undefined) },
        { key: 'country', label: 'Country', required: true },
        { key: 'type', label: 'Type', kind: 'select', options: ['Discharge', 'Load', 'Load and discharge'].map((x) => ({ value: x, label: x })) },
        { key: 'draft', label: 'Maximum draft in metres', kind: 'number', required: true, min: 1, max: 30 },
        { key: 'isps', label: 'ISPS compliant', kind: 'switch' },
      ]}
    />
  );
}
