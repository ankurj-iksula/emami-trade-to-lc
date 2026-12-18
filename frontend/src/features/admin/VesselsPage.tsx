// Purpose: vessel master built from Q88 questionnaires: a reference list of known vessels that an
// admin can correct. The step 3 checks read the Q88 of each nomination, not this list (Q7).
// Scope: list, search, add and edit. IMO is the key: saving with a new IMO adds a new vessel.
import type { Vessel } from '@/api/types';
import { clock } from '@/lib/clock';
import { Fact } from '@/components/ui/Card';
import { Mono, StateText } from '@/components/ui/display';
import { NR, fmt, show } from '@/lib/format';
import { MasterTable } from './MasterTable';
import { isStored } from './stored';

const YEAR = clock().getFullYear();

const has = (key: string) => isStored('vessels', key);

export default function VesselsPage() {
  return (
    <MasterTable<Vessel>
      kind="vessels" title="Vessels" noun="vessel"
      description="Vessel particulars entered by hand, for reference. The step 3 checks read the Q88 that comes with each nomination, not this list."
      rowKey={(r) => r.imo} rowLabel={(r) => r.name} searchText={(r) => `${r.name} ${r.imo} ${r.flag} ${r.owner}`}
      blank={() => ({ imo: '', name: '', flag: '', built: NaN, dwt: NaN, tankCbm: NaN, draft: NaN, cls: '', inClass: true, pi: '', piIG: true, coating: '', isps: true,
        sanctions: 'Clear', last3: [], cleanLast3: true, owner: '', priorNames: 'None', drydock: '', piCover: '', sire: '', tradesWithEmami: 0, pump: '', loa: '', heating: 'Yes', extra: [] })}
      rowTone={(r) => ((has('sanctions') && r.sanctions !== 'Clear') || r.inClass === false ? 'bad' : undefined)}
      columns={[
        { key: 'name', label: 'Vessel', render: (r) => <span>{r.name}<span className="block text-sm font-normal text-ink-500">IMO <Mono>{r.imo}</Mono></span></span>, sort: (r) => r.name },
        { key: 'flag', label: 'Flag', render: (r) => r.flag, sort: (r) => r.flag, hideSm: true },
        { key: 'age', label: 'Age (years)', num: true, render: (r) => show(r.built, (b) => String(YEAR - b)), sort: (r) => (r.built == null ? null : YEAR - r.built) },
        { key: 'dwt', label: 'DWT', num: true, render: (r) => show(r.dwt, fmt), sort: (r) => r.dwt, hideSm: true },
        { key: 'cls', label: 'Class', render: (r) => show(r.cls), sort: (r) => r.cls },
        { key: 'coating', label: 'Coating', render: (r) => show(r.coating), hideSm: true },
        { key: 'sanctions', label: 'Sanctions', render: (r) => (r.sanctions ? <StateText tone={r.sanctions === 'Clear' ? 'ok' : 'bad'}>{r.sanctions}</StateText> : <span className="text-ink-500">{NR}</span>), sort: (r) => r.sanctions },
        { key: 'trades', label: 'Emami trades', num: true, render: (r) => show(r.tradesWithEmami), sort: (r) => r.tradesWithEmami },
      ]}
      detail={(r) => (
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
          <Fact label="Built">{show(r.built, (b) => `${b} (${YEAR - b} years)`)}</Fact>
          <Fact label="Tank capacity">{show(r.tankCbm, (v) => `${fmt(v)} cbm`)}</Fact>
          {has('draft') && <Fact label="Draft">{show(r.draft, (v) => `${v} m`)}</Fact>}
          <Fact label="P and I club">{show(r.pi)}{r.piIG ? ' (IG member)' : ''}</Fact>
          <Fact label="Last drydock">{r.drydock}</Fact>
          <Fact label="SIRE inspection">{r.sire}</Fact>
          {has('last3') && <Fact label="Last 3 cargoes" flag={!r.cleanLast3}>{r.last3.join(', ')}</Fact>}
          {has('pump') && <Fact label="Pumping">{r.pump}</Fact>}
          {has('loa') && <Fact label="LOA / beam">{r.loa}</Fact>}
        </div>
      )}
      fields={() => [
        { key: 'imo', label: 'IMO number', required: true, hint: 'The key for the vessel. A new IMO number adds a new vessel.', validate: (v) => (/^\d{7}$/.test(String(v ?? '').trim()) ? undefined : 'An IMO number has 7 digits.') },
        { key: 'name', label: 'Vessel name', required: true },
        { key: 'flag', label: 'Flag', required: true },
        { key: 'built', label: 'Year built', kind: 'number', required: true, min: 1970, max: YEAR },
        { key: 'dwt', label: 'Deadweight (MT)', kind: 'number', required: true, min: 1000 },
        { key: 'tankCbm', label: 'Tank capacity (cubic metres)', kind: 'number', min: 100 },
        { key: 'draft', label: 'Summer draft (m)', kind: 'number', required: true, min: 1, max: 30 },
        { key: 'cls', label: 'Class society', required: true },
        { key: 'pi', label: 'P and I club', required: true },
        { key: 'coating', label: 'Tank coating', required: true },
        { key: 'owner', label: 'Registered owner', required: true },
        { key: 'sanctions', label: 'Sanctions screening', kind: 'select', options: [{ value: 'Clear', label: 'Clear' }, { value: 'Hit', label: 'Hit' }] },
        { key: 'inClass', label: 'In class', kind: 'switch' },
        { key: 'last3', label: 'Last 3 cargoes', kind: 'lines', required: true, hint: 'One cargo per line, latest first.' },
      ]}
    />
  );
}
