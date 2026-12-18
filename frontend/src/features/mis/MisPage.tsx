// Purpose: MIS and reports, built only from the system's own data (S6-W01, P-M22).
//   - filters: Supplier, Commodity, Bank, Vessel, Lifecycle stage, LC status, Date range (TC received)
//     and Trade, all kept in the URL and combinable (S6-A01, Q-S6-A01-1, Q-S6-F17-1)
//   - the five measures of BRD section 7 for the filtered trades (Q-S6-W05-1)
//   - views: consolidated (one row per bank tranche, Q-S6-A02-1), supplier statistics, bank-wise
//     distribution (every bank), side-by-side comparison, each with Export to Excel of exactly what is
//     shown (S6-A06), and the measures card has its own export; funding codes and confirmation costs only with financing view rights (Q-S6-A06-1)
//   - reports R1 to R12: Excel on demand for the roles that may see the data, a schedule per report set
//     by an administrator, the last scheduled run that failed, download only (Q-S6-A07-1)
// The supplier and vessel filters list the names the trades hold, also the ones not in a master.
// No PDF anywhere (S6-D01, P-M23). Bank limits are not part of the MIS (not in the BRD).
import { useMemo, useState } from 'react';
import { Popover } from '@base-ui/react/popover';
import { Link, useSearchParams } from 'react-router';
import { useAccess, useDownloadReport, useMasters, useMe, useMis, useReports, useSaveReportSchedule, useTrades } from '@/api';
import { byRef } from '@/api/domain';
import type { LcStatus, Masters, MisData, MisChoice, MisFilters, MisRow, Report, ReportSchedule, Stage } from '@/api/types';
import { PageHeader } from '@/components/layout/AppShell';
import { Button, IconButton, LinkButton } from '@/components/ui/Button';
import { Card, CardBody, CardHeader } from '@/components/ui/Card';
import { Badge, Callout, Empty, ErrorState, Mono, PageSkeleton } from '@/components/ui/display';
import { Checkbox, DateInput, Field, Input, Segmented, Select } from '@/components/ui/form';
import { Dialog, Tip } from '@/components/ui/overlay';
import { TabPanel, Tabs } from '@/components/ui/Tabs';
import { Table, TBody, Td, Th, THead, Tr } from '@/components/ui/table';
import { notify, notifyError } from '@/components/ui/toast';
import { fmt, plural, when } from '@/lib/format';
import { tradeText } from '@/features/trades/TradeRef';
import { useUrlParam } from '@/features/admin/shared';
import { BarChart, type Datum } from './BarChart';
import { activeFilters, useExcelExport } from './excel';

const ALL = 'all';
const STAGES: Stage[] = ['Trade confirmation', 'Contract', 'Vessel', 'Financing', 'LC'];
const LC_STATUSES: LcStatus[] = ['Draft', 'Submitted for approval', 'Approved', 'Given to bank', 'Issued'];
const COUNTED_TEXT = 'Counts only LCs with status Approved, Given to bank or Issued.';
/** A supplier with no counted LC and no shipment: shown quietly, so the active ones stand out. */
const idle = (s: MisData['suppliers'][number]) => !s.lcCount && !s.dischargedMt && !s.onTime && !s.delayed;
/** A supplier of the figures: its master record, or its name when it is not in the master. */
const keyOf = (s: MisData['suppliers'][number]) => s.supplierId ?? s.supplier;
const pctText = (n: number | null) => (n == null ? '' : `${n.toFixed(2)}%`);
const millions = (v: number) => `${(v / 1e6).toFixed(1)}M`;

type FilterKey = keyof MisFilters;
const KEYS: FilterKey[] = ['supplier', 'commodity', 'bank', 'vessel', 'stage', 'status', 'trade', 'from', 'to'];
const FILTER_LABEL: Record<FilterKey, string> = { trade: 'Trade', supplier: 'Supplier', commodity: 'Commodity', bank: 'Bank', vessel: 'Vessel', stage: 'Lifecycle stage', status: 'LC status', from: 'TC received from', to: 'TC received to' };

/** Filter values in words, for the schedule. */
function describe(f: Record<string, string>, m: Masters, c: MisData['choices']) {
  const name = (k: string, v: string) =>
    k === 'supplier' ? c.suppliers.find((s) => s.value === v)?.label ?? byRef(m.suppliers, v)?.name ?? v : k === 'commodity' ? ((c) => c?.code || c?.name)(byRef(m.commodities, v)) ?? v
      : k === 'bank' ? m.banks.find((b) => b.id === v)?.name ?? v : k === 'from' || k === 'to' ? when(v) : v;
  const parts = Object.entries(f).filter(([k]) => k in FILTER_LABEL).map(([k, v]) => `${FILTER_LABEL[k as FilterKey]}: ${name(k, v)}`);
  return parts.length ? parts.join(', ') : 'No filters, all records';
}

// ---- Filters ---------------------------------------------------------------------------------

/** The filters, read from and written to the URL in one update so they combine. */
function useFilters() {
  const [params, setParams] = useSearchParams();
  const values = Object.fromEntries(KEYS.map((k) => [k, params.get(k) ?? (k === 'from' || k === 'to' ? '' : ALL)])) as Record<FilterKey, string>;
  const key = JSON.stringify(activeFilters(values));
  const filters = useMemo(() => JSON.parse(key) as MisFilters & Record<string, string>, [key]);
  const set = (k: FilterKey) => (v: string) => setParams(() => { const n = new URLSearchParams(window.location.search); if (!v || v === ALL) n.delete(k); else n.set(k, v); return n; }, { replace: true });
  const clear = () => setParams(() => { const n = new URLSearchParams(window.location.search); KEYS.forEach((k) => n.delete(k)); return n; }, { replace: true });
  return { values, filters, set, clear, active: Object.keys(filters).length };
}
type Filters = ReturnType<typeof useFilters>;

const named = (xs: MisChoice[]) => xs.map((x) => ({ value: x.value, label: x.inMaster ? x.label : `${x.label} (not in the master)` }));
const MORE: FilterKey[] = ['commodity', 'vessel', 'stage', 'trade'];

/** One row of the most used filters; the other four open in a small panel (More filters). */
function FilterBar({ m, c, f }: { m: Masters; c: MisData['choices']; f: Filters }) {
  const trades = useTrades().data ?? [];
  const sel = (k: FilterKey, all: string, xs: { value: string; label: string }[], className = 'w-full sm:w-38') => (
    <Field label={FILTER_LABEL[k]} className={className}>{(id) => <Select id={id} label={FILTER_LABEL[k]} value={f.values[k]} onChange={f.set(k)} options={[{ value: ALL, label: all }, ...xs]} />}</Field>
  );
  const badRange = !!f.values.from && !!f.values.to && f.values.from > f.values.to;
  const moreOn = MORE.filter((k) => f.values[k] !== ALL).length;
  return (
    <Card className="mb-6">
      <div className="flex flex-wrap items-end gap-3 px-5 py-4">
        {sel('supplier', 'All suppliers', named(c.suppliers))}
        {sel('bank', 'All banks', m.banks.map((b) => ({ value: b.id, label: b.name })))}
        {sel('status', 'All LC statuses', LC_STATUSES.map((s) => ({ value: s, label: s })))}
        <Field label={FILTER_LABEL.from} className="w-full sm:w-36">{(id) => <DateInput id={id} value={f.values.from} onChange={f.set('from')} />}</Field>
        <Field label={FILTER_LABEL.to} className="w-full sm:w-36">{(id) => <DateInput id={id} invalid={badRange} aria-describedby={badRange ? 'bad-range' : undefined} value={f.values.to} onChange={f.set('to')} />}</Field>
        <Popover.Root>
          <Popover.Trigger render={<Button icon="filter">{moreOn ? `More filters (${moreOn} on)` : 'More filters (4)'}</Button>} />
          <Popover.Portal>
            <Popover.Positioner sideOffset={8} align="end" className="z-40">
              <Popover.Popup className="w-[min(20rem,calc(100vw-2rem))] space-y-4 rounded-lg border border-line bg-surface p-5 shadow-(--shadow-pop)">
                <Popover.Title className="text-md font-semibold">More filters</Popover.Title>
                {sel('commodity', 'All commodities', m.commodities.map((c) => ({ value: c.id, label: c.code ? `${c.code}, ${c.name}` : c.name })), 'w-full')}
                {sel('vessel', 'All vessels', named(c.vessels), 'w-full')}
                {sel('stage', 'All stages', STAGES.map((s) => ({ value: s, label: s })), 'w-full')}
                {sel('trade', 'All trades', trades.map((t) => ({ value: t.id, label: tradeText(t) })), 'w-full')}
              </Popover.Popup>
            </Popover.Positioner>
          </Popover.Portal>
        </Popover.Root>
        <div className="ml-auto flex h-9 items-center text-sm text-ink-500" aria-live="polite">
          {f.active > 0 ? <Button variant="ghost" size="sm" aria-label="Clear filters" onClick={f.clear}>Clear</Button> : 'All records'}
        </div>
      </div>
      {badRange && <p id="bad-range" role="alert" className="px-5 pb-3 text-sm text-bad">The end date is before the start date.</p>}
      <p className="border-t border-line px-5 py-3 text-sm text-ink-500">The date range uses the date the trade confirmation email was received. Only records a user has confirmed are included.</p>
    </Card>
  );
}

// ---- Measures --------------------------------------------------------------------------------

type Exp = ReturnType<typeof useExcelExport>;
/** The Excel export of one view. The label names the view, so each button reads differently to a screen reader. */
function ExportButton({ what, onClick, busy, disabled }: { what: string; onClick: () => void; busy: boolean; disabled?: boolean }) {
  return <Button size="sm" icon="excel" aria-label={`Export to Excel, ${what}`} busy={busy} disabled={disabled} onClick={onClick}>Export to Excel</Button>;
}

function Measures({ d, f, exp }: { d: MisData['measures']; f: Filters; exp: Exp }) {
  const list: [string, number | null, string, string?][] = [
    ['TC email to trade confirmed, average', d.tcToConfirmedHours, ' hours'],
    ['Vessel approved to LC draft approved, average', d.vesselToLcApprovedDays, ' days'],
    ['Extracted fields that users edited', d.editedSharePct, '%'],
    ['Differences between TC and contract', d.variancesPerTrade, ' per trade'],
    ['Emails not linked to a trade', d.unlinkedEmails, '', d.unlinkedEmailsScope ? `Counts ${d.unlinkedEmailsScope}.` : undefined],
  ];
  return (
    <Card className="mb-6">
      <CardHeader title="Measures" meta="For the trades in the filtered view, unless a measure says otherwise"
        actions={<ExportButton what="measures" busy={exp.busyView === 'mis-measures'} onClick={() => exp.run('mis-measures', f.filters, list.length)} />} />
      <dl className="grid grid-cols-1 divide-line max-md:divide-y md:grid-cols-5 md:divide-x">
        {list.map(([label, v, unit, note]) => (
          <div key={label} className="flex flex-col justify-between gap-1 px-5 py-4">
            <dt className="text-sm text-ink-600">{label}</dt>
            <dd className={v == null ? 'text-base text-ink-500' : 'num text-xl font-semibold text-ink-950'}>{v == null ? 'No data yet' : `${v}${unit}`}{note && <span className="mt-1 block text-sm font-normal text-ink-500">{note}</span>}</dd>
          </div>
        ))}
      </dl>
    </Card>
  );
}

// ---- Views -----------------------------------------------------------------------------------

function NoMatch({ any, onClear }: { any: boolean; onClear: () => void }) {
  return any
    ? <Empty title="No records match these filters." action={<Button onClick={onClear}>Clear filters</Button>}>Change or clear a filter to see more records.</Empty>
    : <Empty icon="chart" title="No confirmed trade yet">A trade appears here once a user confirms its trade confirmation.</Empty>;
}

/** An empty cell stays empty: no value is filled in (S6-O01). */
const blank = null;
function cell<T>(v: T | null | undefined, f: (x: T) => string = String) { return v == null || v === '' ? blank : f(v); }
const DATE_COLS = [['tcReceived', 'TC received'], ['tcConfirmed', 'TC confirmed'], ['contractConfirmed', 'Contract confirmed'], ['vesselApproved', 'Vessel approved'],
  ['allocationApproved', 'Finance go-ahead'], ['lcSubmitted', 'LC draft submitted'], ['lcPackApproved', 'LC draft approved'], ['lcSent', 'LC given to bank'],
  ['lcIssued', 'LC issued']] as const;

function RowsView({ data, m, fin, f, exp }: { data: MisData; m: Masters; fin: boolean; f: Filters; exp: Exp }) {
  const bank = (id: string | null) => (id ? m.banks.find((b) => b.id === id)?.name ?? id : null);
  const fromTc = <span className="block text-xs text-ink-500">From TC</span>;
  return (
    <Card>
      <CardHeader title="Consolidated view" meta={`${plural(data.rows.length, 'row')}. One row for each LC line. Scroll sideways for more columns.`}
        actions={<ExportButton what="consolidated view" busy={exp.busyView === 'mis'} disabled={!data.rows.length} onClick={() => exp.run('mis', f.filters, data.rows.length)} />} />
      <CardBody className="border-b border-line text-sm text-ink-600">Quantity and price marked From TC come from the trade confirmation until the contract is confirmed. Columns of later steps stay empty until those steps are approved.</CardBody>
      {data.rows.length === 0 ? <NoMatch any={f.active > 0} onClear={f.clear} /> : (
        <Table label="Consolidated view" scroll>
          <thead className="max-md:hidden">
            <tr className="border-b border-line bg-surface-2">
              <th className="bg-surface-2 md:sticky md:left-0 md:z-1 md:shadow-[1px_0_0_var(--color-line)]"><span className="sr-only">Trade ID</span></th>
              {([['Trade', 6], ['Vessel', 2], ['Financing', fin ? 4 : 2], ['LC', 4], ['Dates', DATE_COLS.length]] as const).map(([g, n]) => <th key={g} scope="colgroup" colSpan={n} className="h-8 border-l border-line px-4 text-left text-xs font-semibold text-ink-800">{g}</th>)}
            </tr>
            <tr className="border-b border-line bg-surface-2">
            <Th className="bg-surface-2 md:sticky md:left-0 md:z-1 md:shadow-[1px_0_0_var(--color-line)]">Trade ID</Th><Th>TC number</Th><Th>Contract ref</Th><Th>Supplier</Th><Th>Commodity</Th><Th num>Quantity (MT)</Th><Th num>Price (USD per MT)</Th>
            <Th>Vessel</Th><Th num>Discharged (MT)</Th><Th>Bank</Th><Th num>LC quantity (MT)</Th>{fin && <><Th>Funding code</Th><Th num>Confirmation cost</Th></>}
            <Th>LC number</Th><Th num>LC amount (USD)</Th><Th>LC status</Th><Th>Lifecycle stage</Th>
            {DATE_COLS.map(([k, l]) => <Th key={k}>{l}</Th>)}
            </tr>
          </thead>
          <TBody>{data.rows.map((r: MisRow, i) => (
            <Tr key={i}>
              <Td label="Trade ID" strong className="bg-surface md:sticky md:left-0 md:z-1 md:shadow-[1px_0_0_var(--color-line)]"><Link to={`/trades/${r.tradeId}`} className="font-medium text-brand-700 hover:underline"><Mono>{r.tradeId}</Mono></Link></Td>
              <Td label="TC number"><span className="whitespace-nowrap">{r.tcNo}</span></Td>
              <Td label="Contract ref" className="max-md:empty:hidden md:whitespace-nowrap">{cell(r.contractNo)}</Td>
              <Td label="Supplier" className="max-md:empty:hidden md:whitespace-nowrap">{r.supplier}{!r.supplierInMaster && <Badge tone="warn" className="ml-1">Not in master</Badge>}</Td>
              <Td label="Commodity" className="max-md:empty:hidden md:whitespace-nowrap">{r.commodityMaster ?? r.commodity}{!r.commodityMaster && r.commodity && <Badge tone="warn" className="ml-1">Not in master</Badge>}</Td>
              <Td label="Quantity (MT)" num className="max-md:empty:hidden">{r.qtyMt != null && <span>{fmt(r.qtyMt)}{r.fromTc && fromTc}</span>}</Td>
              <Td label="Price (USD per MT)" num className="max-md:empty:hidden">{r.priceUsd != null ? <span>{fmt(r.priceUsd)}{r.fromTc && fromTc}</span> : r.qtyMt != null && '-'}</Td>
              <Td label="Vessel" className="max-md:empty:hidden md:whitespace-nowrap">{cell(r.vessel)}</Td>
              <Td label="Discharged (MT)" num className="max-md:empty:hidden">{cell(r.dischargedMt, fmt)}</Td>
              <Td label="Bank" className="max-md:empty:hidden md:whitespace-nowrap">{cell(bank(r.bank))}</Td>
              <Td label="LC quantity (MT)" num className="max-md:empty:hidden">{cell(r.allocatedMt, fmt)}</Td>
              {fin && <><Td label="Funding code" className="max-md:empty:hidden md:whitespace-nowrap">{cell(r.fundingCode)}</Td><Td label="Confirmation cost" num className="max-md:empty:hidden">{cell(r.confPct, (x) => pctText(x))}</Td></>}
              <Td label="LC number" className="max-md:empty:hidden md:whitespace-nowrap">{cell(r.lcNo)}</Td>
              <Td label="LC amount (USD)" num className="max-md:empty:hidden">{r.lcAmountUsd == null && r.lcStatus ? '-' : cell(r.lcAmountUsd, fmt)}</Td>
              <Td label="LC status" className="max-md:empty:hidden md:whitespace-nowrap">{cell(r.lcStatus)}</Td>
              <Td label="Lifecycle stage" className="max-md:empty:hidden md:whitespace-nowrap">{r.stage}</Td>
              {DATE_COLS.map(([k, l]) => <Td key={k} label={l} className="whitespace-nowrap max-md:empty:hidden">{cell(r.dates[k], when)}</Td>)}
            </Tr>
          ))}</TBody>
        </Table>
      )}
    </Card>
  );
}

function SuppliersView({ data, fin, f, exp }: { data: MisData; fin: boolean; f: Filters; exp: Exp }) {
  const chart: Datum[] = data.suppliers.filter((s) => s.totalUsd > 0).map((s) => ({ label: s.supplier, value: s.totalUsd, note: plural(s.lcCount, 'LC') }));
  return (
    <Card>
      <CardHeader title="Supplier statistics" meta={COUNTED_TEXT} actions={<><Tip content="The average confirmation cost is a simple average of the counted LCs. Discharged is the sum of the supplier's discharge events. On time means the vessel left on or before the last day of the contract shipment period. A trade with no departure date is in neither count."><IconButton size="sm" icon="info" label="How these figures are worked out" /></Tip><ExportButton what="supplier statistics" busy={exp.busyView === 'mis-suppliers'} disabled={!data.suppliers.length} onClick={() => exp.run('mis-suppliers', f.filters, data.suppliers.length)} /></>} />
      {data.suppliers.length === 0 ? <NoMatch any={f.active > 0} onClear={f.clear} /> : (<>
        <Table label="Supplier statistics">
          <THead><Th>Supplier</Th><Th num>LCs counted</Th><Th num>Total value (USD)</Th>{fin && <Th num>Average confirmation cost</Th>}<Th num>Discharged (MT)</Th><Th num>On time</Th><Th num>Delayed</Th></THead>
          <TBody>{data.suppliers.map((s) => (
            <Tr key={keyOf(s)} className={idle(s) ? 'text-ink-500' : undefined}>
              <Td label="Supplier" strong className={idle(s) ? 'text-ink-500' : undefined}>{s.supplier}{!s.supplierInMaster && <Badge tone="warn" className="ml-2">Not in master</Badge>}</Td>
              <Td label="LCs counted" num>{s.lcCount}</Td>
              <Td label="Total value (USD)" num>{fmt(s.totalUsd)}</Td>
              {fin && <Td label="Average confirmation cost" num>{s.avgConfPct == null ? 'None' : pctText(s.avgConfPct)}</Td>}
              <Td label="Discharged (MT)" num>{fmt(s.dischargedMt)}</Td>
              <Td label="On time" num>{s.onTime}</Td>
              <Td label="Delayed" num>{s.delayed}</Td>
            </Tr>))}</TBody>
        </Table>
        <CardBody className="border-t border-line">{chart.length > 1 ? <BarChart title="Total value of counted LCs by supplier, USD million" data={chart} format={millions} label="Total value of counted LCs by supplier in USD million" horizontal height={Math.max(140, chart.length * 44)} /> : <p className="text-sm text-ink-500">A chart shows here when two or more suppliers have counted LCs.</p>}</CardBody>
      </>)}
    </Card>
  );
}

function BanksView({ data, m, fin, f, exp }: { data: MisData; m: Masters; fin: boolean; f: Filters; exp: Exp }) {
  const name = (id: string) => m.banks.find((b) => b.id === id)?.name ?? id;
  const chart: Datum[] = data.banks.filter((b) => b.lcValueUsd > 0).map((b) => ({ label: m.banks.find((x) => x.id === b.bank)?.short ?? b.bank, value: b.lcValueUsd, note: plural(b.lcCount, 'LC') }));
  return (
    <Card>
      <CardHeader title="Bank-wise distribution" meta={COUNTED_TEXT} actions={<><Tip content="Every bank in the Bank Master is listed, also banks with no LC. The average confirmation cost is a simple average of the counted LCs."><IconButton size="sm" icon="info" label="How these figures are worked out" /></Tip><ExportButton what="bank-wise distribution" busy={exp.busyView === 'mis-banks'} disabled={!data.banks.length} onClick={() => exp.run('mis-banks', f.filters, data.banks.length)} /></>} />
      {data.banks.length === 0 ? <NoMatch any={f.active > 0} onClear={f.clear} /> : (<>
        <Table label="Bank-wise distribution">
          <THead><Th>Bank</Th><Th num>LCs counted</Th><Th num>LC value (USD)</Th>{fin && <Th num>Average confirmation cost</Th>}</THead>
          <TBody>{data.banks.map((b) => (
            <Tr key={b.bank} className={b.lcCount ? undefined : 'text-ink-500'}>
              <Td label="Bank" strong className={b.lcCount ? undefined : 'text-ink-500'}>{name(b.bank)}</Td>
              <Td label="LCs counted" num>{b.lcCount}</Td>
              <Td label="LC value (USD)" num>{fmt(b.lcValueUsd)}</Td>
              {fin && <Td label="Average confirmation cost" num>{b.avgConfPct == null ? 'None' : pctText(b.avgConfPct)}</Td>}
            </Tr>))}</TBody>
        </Table>
        <CardBody className="border-t border-line">{chart.length > 1 ? <BarChart title="Value of counted LCs by bank, USD million" data={chart} format={millions} label="Value of counted LCs by bank in USD million" horizontal height={Math.max(140, chart.length * 44)} /> : <p className="text-sm text-ink-500">A chart shows here when two or more banks have counted LCs.</p>}</CardBody>
      </>)}
    </Card>
  );
}

function CompareView({ data, m, fin, f, exp }: { data: MisData; m: Masters; fin: boolean; f: Filters; exp: Exp }) {
  const [params, setParams] = useSearchParams();
  const kind = params.get('cmp') === 'banks' ? 'banks' : 'suppliers';
  // One "pick" for each choice, because a supplier name can hold a comma.
  const pick = params.getAll('pick');
  const write = (next: Record<string, string>) => setParams(() => { const n = new URLSearchParams(window.location.search); for (const [k, v] of Object.entries(next)) { if (v) n.set(k, v); else n.delete(k); } return n; }, { replace: true });
  // Read the address bar, not the last render, so quick clicks in a row all count.
  const toggle = (id: string, on: boolean) => setParams(() => {
    const n = new URLSearchParams(window.location.search); const cur = n.getAll('pick').filter((x) => x !== id);
    n.delete('pick');
    for (const x of on ? [...cur, id] : cur) n.append('pick', x);
    return n;
  }, { replace: true });
  const choices = kind === 'banks' ? data.banks.map((b) => ({ id: b.bank, label: m.banks.find((x) => x.id === b.bank)?.name ?? b.bank })) : data.suppliers.map((s) => ({ id: keyOf(s), label: s.supplier }));
  const chosen = choices.filter((c) => pick.includes(c.id));
  type Line = [string, (id: string) => string];
  const sup = (id: string) => data.suppliers.find((s) => keyOf(s) === id);
  const bnk = (id: string) => data.banks.find((b) => b.bank === id);
  const lines: Line[] = kind === 'banks' ? [
    ['LCs counted', (id) => String(bnk(id)?.lcCount ?? 0)],
    ['LC value (USD)', (id) => fmt(bnk(id)?.lcValueUsd ?? 0)],
    ...(fin ? [['Average confirmation cost', (id: string) => pctText(bnk(id)?.avgConfPct ?? null) || 'None'] as Line] : []),
  ] : [
    ['LCs counted', (id) => String(sup(id)?.lcCount ?? 0)],
    ['Total value (USD)', (id) => fmt(sup(id)?.totalUsd ?? 0)],
    ...(fin ? [['Average confirmation cost', (id: string) => pctText(sup(id)?.avgConfPct ?? null) || 'None'] as Line] : []),
    ['Discharged (MT)', (id) => fmt(sup(id)?.dischargedMt ?? 0)],
    ['On time', (id) => String(sup(id)?.onTime ?? 0)],
    ['Delayed', (id) => String(sup(id)?.delayed ?? 0)],
  ];
  const word = kind === 'banks' ? 'banks' : 'suppliers';
  return (
    <Card>
      <CardHeader title="Side-by-side comparison" meta="The same filters apply to every column."
        actions={<ExportButton what="comparison" busy={exp.busyView === 'mis-compare'} disabled={chosen.length < 2} onClick={() => exp.run('mis-compare', { ...f.filters, kind, pick: chosen.map((c) => c.id) }, lines.length)} />} />
      <CardBody className="space-y-3 border-b border-line">
        <Segmented label="Compare" value={kind} onChange={(v) => write({ cmp: v === 'banks' ? 'banks' : '', pick: '' })} options={[{ value: 'suppliers', label: 'Suppliers' }, { value: 'banks', label: 'Banks' }]} />
        <fieldset>
          <legend className="mb-2 text-sm font-medium text-ink-800">Choose two or more {word}</legend>
          <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">{choices.map((c) => <Checkbox key={c.id} checked={pick.includes(c.id)} onChange={(on) => toggle(c.id, on)} label={c.label} />)}</div>
        </fieldset>
      </CardBody>
      {chosen.length < 2 ? <Empty icon="chart" title={`Choose two or more ${word}`}>Their figures then show here side by side, one column each.</Empty> : (
        <Table label={`Comparison of ${word}`}>
          <THead><Th>Measure</Th>{chosen.map((c) => <Th key={c.id} num>{c.label}</Th>)}</THead>
          <TBody>{lines.map(([label, get]) => (
            <Tr key={label}><Td label="Measure" strong>{label}</Td>{chosen.map((c) => <Td key={c.id} label={c.label} num>{get(c.id)}</Td>)}</Tr>
          ))}</TBody>
        </Table>
      )}
      <p className="border-t border-line px-5 py-3 text-sm text-ink-500">{COUNTED_TEXT}</p>
    </Card>
  );
}

// ---- Reports ---------------------------------------------------------------------------------

const EVERY: Record<ReportSchedule['every'], string> = { day: 'Every day', week: 'Every week', month: 'Every month' };

function ScheduleDialog({ report, filters, m, c, onClose }: { report: Report; filters: Record<string, string>; m: Masters; c: MisData['choices']; onClose: () => void }) {
  const save = useSaveReportSchedule();
  const [every, setEvery] = useState<ReportSchedule['every']>(report.schedule?.every ?? 'week');
  const [at, setAt] = useState(report.schedule?.at ?? '08:00');
  const [useNew, setUseNew] = useState(!report.schedule);
  const f = useNew ? filters : report.schedule?.filters ?? {};
  const badTime = !/^([01]\d|2[0-3]):[0-5]\d$/.test(at);
  const go = () => {
    if (badTime) return;
    save.mutate([report.id, { every, at, filters: f }], { onSuccess: () => { notify('Schedule saved', { description: `${report.name}: ${EVERY[every].toLowerCase()} at ${at}.` }); onClose(); }, onError: notifyError });
  };
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()} title={`Schedule: ${report.name}`} description="The system makes the Excel file at the set time and keeps it here for download. It is not emailed."
      footer={<><Button onClick={onClose}>Cancel</Button><Button variant="primary" icon="calendar" busy={save.isPending} disabled={badTime} onClick={go}>Save schedule</Button></>}>
      <div className="space-y-4">
        <div><div className="mb-1.5 text-sm font-medium text-ink-800">How often</div><Segmented label="How often" value={every} onChange={(v) => setEvery(v as ReportSchedule['every'])} options={[{ value: 'day', label: 'Every day' }, { value: 'week', label: 'Every week' }, { value: 'month', label: 'Every month' }]} /></div>
        <Field label="Time" error={badTime ? 'Enter a time, for example 08:00.' : undefined}>{(id, d) => <Input id={id} aria-describedby={d} type="time" value={at} invalid={badTime} onChange={(e) => setAt(e.target.value)} className="w-36" />}</Field>
        <div className="space-y-1.5">
          <div className="text-sm font-medium text-ink-800">Filters</div>
          {report.schedule && <Checkbox checked={useNew} onChange={setUseNew} label="Use the filters set on the page now" />}
          <p className="text-base text-ink-800">{describe(f, m, c)}</p>
        </div>
      </div>
    </Dialog>
  );
}

function ReportsView({ m, c, f }: { m: Masters; c: MisData['choices']; f: Filters }) {
  const reports = useReports();
  const dl = useDownloadReport();
  const save = useSaveReportSchedule();
  const admin = !!useMe().data?.isAdmin;
  const [editing, setEditing] = useState<Report | null>(null);
  if (reports.isPending) return <PageSkeleton />;
  if (reports.error) return <ErrorState error={reports.error} onRetry={() => reports.refetch()} />;
  const getFile = (id: string) => dl.mutate([id, f.filters], {
    onSuccess: (x) => { window.open(x.url, '_blank', 'noopener'); notify('Excel file ready', { description: x.fileName }); }, onError: notifyError,
  });
  const openRun = (url: string) => { window.open(url, '_blank', 'noopener'); };
  return (
    <Card>
      <CardHeader title="Reports" meta="Each report downloads as an Excel file with the filters above." />
      <CardBody className="border-b border-line text-sm text-ink-600">
        A report can also run on a schedule. Scheduled files are kept here for download; they are not emailed. {admin ? 'You can set the schedules.' : 'Only an administrator can set a schedule.'}
      </CardBody>
      <Table label="Reports">
        <THead><Th className="w-16">Code</Th><Th>Report</Th><Th>Schedule</Th><Th>Last runs</Th><Th><span className="sr-only">Actions</span></Th></THead>
        <TBody>{reports.data.map((r) => (
          <Tr key={r.id}>
            <Td label="Code"><Mono>{r.id}</Mono></Td>
            <Td label="Report" strong>{r.name}<span className="block text-sm font-normal text-ink-600">{r.covers}</span></Td>
            <Td label="Schedule">{r.schedule ? <span className="text-sm">{EVERY[r.schedule.every]} at {r.schedule.at}<span className="block text-ink-500">{describe(r.schedule.filters, m, c)}</span></span> : <span className="text-sm text-ink-500">No schedule</span>}</Td>
            <Td label="Last runs">{r.failure && <p className="mb-1 max-w-72 text-sm text-bad">The scheduled run on {when(r.failure.at)} did not work. {r.failure.message}</p>}{r.runs.length ? (
              <ul className="space-y-1">{r.runs.slice(0, 3).map((x) => <li key={x.at} className="text-sm"><LinkButton onClick={() => openRun(x.url)}>{when(x.at)}</LinkButton></li>)}</ul>
            ) : <span className="text-sm text-ink-500">{!r.canRun ? 'Not shown for your role' : r.schedule ? 'No run yet' : 'None'}</span>}</Td>
            <Td className="text-right">
              <div className="flex flex-wrap justify-end gap-2">
                {r.canRun ? <Button size="sm" icon="excel" busy={dl.isPending && dl.variables?.[0] === r.id} onClick={() => getFile(r.id)}>Excel</Button> : <span className="self-center text-sm text-ink-500">Not for your role</span>}
                {admin && <Button size="sm" icon="calendar" onClick={() => setEditing(r)}>{r.schedule ? 'Change schedule' : 'Schedule'}</Button>}
                {admin && r.schedule && <Button size="sm" variant="ghost" busy={save.isPending && save.variables?.[0] === r.id} onClick={() => save.mutate([r.id, null], { onSuccess: () => notify('Schedule removed', { description: r.name }), onError: notifyError })}>Remove schedule</Button>}
              </div>
            </Td>
          </Tr>
        ))}</TBody>
      </Table>
      {editing && <ScheduleDialog key={editing.id} report={editing} filters={f.filters} m={m} c={c} onClose={() => setEditing(null)} />}
    </Card>
  );
}

// ---- Page ------------------------------------------------------------------------------------

export default function MisPage() {
  const masters = useMasters();
  const f = useFilters();
  const q = useMis(f.filters);
  const fin = useAccess('financing').canView;
  const exp = useExcelExport();
  const [view, setView] = useUrlParam('view', 'rows');

  if (masters.isPending || q.isPending) return <PageSkeleton />;
  const err = masters.error ?? q.error;
  if (err || !masters.data || !q.data) return <ErrorState error={err} onRetry={() => { masters.refetch(); q.refetch(); }} />;
  const m = masters.data; const data = q.data;

  return (
    <>
      <PageHeader title="MIS and reports" description="One view of every confirmed trade from trade confirmation to LC, with supplier and bank figures and Excel exports. All figures come from this system." />
      <FilterBar m={m} c={data.choices} f={f} />
      <Measures d={data.measures} f={f} exp={exp} />
      {!fin && <div className="mb-6"><Callout tone="neutral" icon="lock">Funding codes and confirmation costs are not shown for your role.</Callout></div>}
      <Tabs label="MIS views" value={view} onChange={setView} tabs={[
        { value: 'rows', label: 'Consolidated view', count: data.rows.length },
        { value: 'suppliers', label: 'Suppliers' },
        { value: 'banks', label: 'Banks' },
        { value: 'compare', label: 'Compare' },
        { value: 'reports', label: 'Reports' },
      ]}>
        <TabPanel value="rows"><RowsView data={data} m={m} fin={fin} f={f} exp={exp} /></TabPanel>
        <TabPanel value="suppliers"><SuppliersView data={data} fin={fin} f={f} exp={exp} /></TabPanel>
        <TabPanel value="banks"><BanksView data={data} m={m} fin={fin} f={f} exp={exp} /></TabPanel>
        <TabPanel value="compare"><CompareView data={data} m={m} fin={fin} f={f} exp={exp} /></TabPanel>
        <TabPanel value="reports"><ReportsView m={m} c={data.choices} f={f} /></TabPanel>
      </Tabs>
    </>
  );
}
