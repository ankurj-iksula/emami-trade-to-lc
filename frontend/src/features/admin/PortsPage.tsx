// Purpose: port master. Discharge port draft is used in the vessel check in step 3.
// Scope: list, search, filter by load or discharge, add and edit.
import type { Port } from '@/api/types';
import { Badge, StateText } from '@/components/ui/display';
import { Segmented } from '@/components/ui/form';
import { MasterTable } from './MasterTable';
import { useUrlParam } from './shared';
import { NR, show } from '@/lib/format';

export default function PortsPage() {
  const [type, setType] = useUrlParam('type', 'all');
  return (
    <MasterTable<Port>
      kind="ports" title="Ports" noun="port"
      description="Load and discharge ports. The discharge port draft is checked against the vessel draft in step 3."
      rowKey={(r) => r.id} rowLabel={(r) => r.name} searchText={(r) => `${r.name} ${r.country}`}
      blank={() => ({ id: '', name: '', country: '', type: 'Discharge', draft: NaN, isps: true })}
      filter={(m) => ({
        control: <Segmented label="Port type" value={type} onChange={setType} options={[
          { value: 'all', label: 'All', count: m.ports.length },
          { value: 'Load', label: 'Load', count: m.ports.filter((p) => p.type === 'Load').length },
          { value: 'Discharge', label: 'Discharge', count: m.ports.filter((p) => p.type === 'Discharge').length }]} />,
        test: (r) => type === 'all' || r.type === type,
      })}
      columns={[
        { key: 'name', label: 'Port', render: (r) => r.name, sort: (r) => r.name },
        { key: 'country', label: 'Country', render: (r) => show(r.country), sort: (r) => r.country },
        { key: 'type', label: 'Type', render: (r) => <Badge tone={r.type === 'Discharge' ? 'info' : 'neutral'} icon="anchor">{r.type}</Badge>, sort: (r) => r.type },
        { key: 'draft', label: 'Max draft (m)', num: true, render: (r) => show(r.draft, (d) => d.toFixed(1)), sort: (r) => r.draft },
        { key: 'isps', label: 'ISPS', render: (r) => (r.isps == null ? <span className="text-ink-500">{NR}</span> : <StateText tone={r.isps ? 'ok' : 'bad'}>{r.isps ? 'Compliant' : 'Not compliant'}</StateText>) },
      ]}
      fields={() => [
        { key: 'id', label: 'System code', required: true, validate: (v) => (/^[a-z0-9-]+$/.test(String(v ?? '')) ? undefined : 'Use lower-case letters, digits and dashes only.') },
        { key: 'name', label: 'Port name', required: true },
        { key: 'country', label: 'Country', required: true },
        { key: 'type', label: 'Type', kind: 'select', options: [{ value: 'Discharge', label: 'Discharge' }, { value: 'Load', label: 'Load' }] },
        { key: 'draft', label: 'Maximum draft in metres', kind: 'number', required: true, min: 1, max: 30 },
        { key: 'isps', label: 'ISPS compliant', kind: 'switch' },
      ]}
    />
  );
}
