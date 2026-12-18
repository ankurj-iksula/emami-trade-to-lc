// Purpose: port master, a reference list. No step reads it and no vessel check uses the draft.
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
      description="Load and discharge ports. This list is for reference. The maximum draft is not compared with the vessel in step 3."
      rowKey={(r) => r.id} rowLabel={(r) => r.name} searchText={(r) => `${r.name} ${r.country}`}
      blank={() => ({ id: 'new', name: '', country: '', type: 'Discharge', draft: NaN, isps: true })}
      filter={(m) => ({
        control: <Segmented label="Port type" value={type} onChange={setType} options={[
          { value: 'all', label: 'All', count: m.ports.length },
          { value: 'Load', label: 'Load', count: m.ports.filter((p) => p.type !== 'Discharge').length },
          { value: 'Discharge', label: 'Discharge', count: m.ports.filter((p) => p.type !== 'Load').length }]} />,
        test: (r) => type === 'all' || r.type === type || r.type === 'Load and discharge',
      })}
      columns={[
        { key: 'name', label: 'Port', render: (r) => r.name, sort: (r) => r.name },
        { key: 'country', label: 'Country', render: (r) => show(r.country), sort: (r) => r.country },
        { key: 'type', label: 'Type', render: (r) => r.type, sort: (r) => r.type },
        { key: 'draft', label: 'Max draft (m)', num: true, render: (r) => show(r.draft, (d) => d.toFixed(1)), sort: (r) => r.draft },
        { key: 'isps', label: 'ISPS', render: (r) => (r.isps == null ? <span className="text-ink-500">{NR}</span> : r.isps ? 'Compliant' : <Badge tone="warn">Not compliant</Badge>) },
      ]}
      fields={() => [
        { key: 'name', label: 'Port name', required: true },
        { key: 'country', label: 'Country', required: true },
        { key: 'type', label: 'Type', kind: 'select', options: ['Discharge', 'Load', 'Load and discharge'].map((x) => ({ value: x, label: x })) },
        { key: 'draft', label: 'Maximum draft in metres', kind: 'number', required: true, min: 1, max: 30 },
        { key: 'isps', label: 'ISPS compliant', kind: 'switch' },
      ]}
    />
  );
}
