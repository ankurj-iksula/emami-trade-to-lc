// Purpose: the LC register: every LC draft and LC made for a trade, with its status (Draft,
// Submitted for approval, Approved, Given to bank, Issued, Q13), bank, supplier, amount and the LC
// number once the user records it (Q12). A draft on hold or cancelled carries that mark; a cancelled one
// counts in no total. Each row names its trade by ID and by the broker's TC number. Desktop shows an AG Grid with sortable columns and a pinned
// total row; phones show cards. A row opens the LC detail in a drawer. Filters are kept in the URL.
// Funding code and confirmation cost show only to users who may view financing; the API sends null
// to everyone else (Q-S6-A06-1). Export to Excel holds the rows shown, with the filters applied.
// Scope: read-only. Maturity and payment are not in the build (P-M27).
import { useMemo, useState, type ReactNode } from 'react';
import { Link } from 'react-router';
import { AgGridReact } from 'ag-grid-react';
import { CellStyleModule, ClientSideRowModelModule, ModuleRegistry, PinnedRowModule, RowStyleModule, themeQuartz, ValidationModule, type ColDef, type ICellRendererParams } from 'ag-grid-community';
import { useAccess, useExportView, useLcs, useMasters, useTrades } from '@/api';
import { byRef } from '@/api/domain';
import type { Lc, Masters } from '@/api/types';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Empty, ErrorState, Mono, PageSkeleton } from '@/components/ui/display';
import { Select } from '@/components/ui/form';
import { Drawer } from '@/components/ui/overlay';
import { PageHeader } from '@/components/layout/AppShell';
import { notify, notifyError } from '@/components/ui/toast';
import { fmt, plural, usd, usdM, when } from '@/lib/format';
import { SearchBox, Toolbar, useUrlParam } from '@/features/admin/shared';
import { tcText } from '@/features/trades/TradeRef';
import { LC_STATUSES, LcDrawer, LcStatusBadge } from './LcDrawer';

// Only the grid features this page uses, to keep the bundle small. ValidationModule reports a
// missing module in development and is dropped from the production build.
ModuleRegistry.registerModules([ClientSideRowModelModule, PinnedRowModule, RowStyleModule, CellStyleModule, ...(import.meta.env.DEV ? [ValidationModule] : [])]);

const theme = themeQuartz.withParams({
  fontFamily: 'var(--font-sans)', fontSize: 14, headerFontSize: 13, headerFontWeight: 500,
  foregroundColor: 'var(--color-ink-950)', headerTextColor: 'var(--color-ink-600)', backgroundColor: 'var(--color-surface)',
  chromeBackgroundColor: 'var(--color-surface-2)', borderColor: 'var(--color-line)', accentColor: 'var(--color-brand-600)',
  rowHeight: 68, headerHeight: 40, wrapperBorder: false, wrapperBorderRadius: 0, cellHorizontalPadding: 12,
  columnBorder: false, headerColumnBorder: false, headerColumnResizeHandleColor: 'transparent',
});

/** Two lines in one cell: the value and, under it, the detail that belongs to it. */
const two = (a: ReactNode, b?: ReactNode) => (
  <span className="flex h-full flex-col justify-center leading-tight"><span className="truncate">{a}</span>{b != null && <span className="truncate text-sm text-ink-500">{b}</span>}</span>
);
type Row = Lc & { bankShort: string; supplierShort: string; total?: boolean };
const supplierLine = (r: Row) => [r.supplierShort, r.commodity].filter(Boolean).join(', ');
const cell = (fn: (r: Row) => ReactNode) => (p: ICellRendererParams<Row>) => (p.data ? (p.data.total ? null : fn(p.data)) : null);

function columns(finView: boolean, trades: Set<string>): ColDef<Row>[] {
  const first = { paddingLeft: '20px' };
  const cols: (ColDef<Row> | false)[] = [
    { field: 'no', headerName: 'LC number', minWidth: 170, flex: 1, cellStyle: first, headerClass: 'pl-5!',
      cellRenderer: (p: ICellRendererParams<Row>) => p.data?.total ? <strong>Total</strong> : p.data ? two(p.data.no ? <Mono className="font-medium">{p.data.no}</Mono> : <span className="text-ink-500">Not issued yet</span>, p.data.issued ? `Issued ${when(p.data.issued)}` : undefined) : null,
      comparator: (a: string | null, b: string | null, na, nb) => (na.data?.issued ? Date.parse(na.data.issued) : 0) - (nb.data?.issued ? Date.parse(nb.data.issued) : 0) || (a ?? '').localeCompare(b ?? '') },
    { field: 'status', headerName: 'Status', flex: 0.5, minWidth: 170, cellRenderer: cell((r) => <span className="flex h-full items-center"><LcStatusBadge lc={r} /></span>) },
    { field: 'supplierShort', headerName: 'Bank and supplier', flex: 2, minWidth: 206, cellRenderer: cell((r) => two(<span className="font-medium">{r.bankShort}{r.name ? `, ${r.name}` : ''}</span>, <span className="line-clamp-2 whitespace-normal" title={supplierLine(r)}>{supplierLine(r)}</span>)) },
    { field: 'qty', headerName: 'Qty (MT)', type: 'rightAligned', flex: 0.4, minWidth: 86, valueFormatter: (p) => (p.value == null ? '' : fmt(p.value)), cellClass: 'ag-right-aligned-cell num whitespace-nowrap' },
    { field: 'amount', headerName: 'Amount (USD)', type: 'rightAligned', flex: 0.5, minWidth: 116, cellClass: 'ag-right-aligned-cell num whitespace-nowrap',
      cellRenderer: (p: ICellRendererParams<Row>) => (p.data ? <span className="flex h-full flex-col items-end justify-center leading-tight"><span>{fmt(p.data.amount)}</span>{!p.data.total && p.data.tenorDays != null && <span className="text-sm text-ink-500">{p.data.tenorDays} days</span>}</span> : null) },
    finView && { field: 'fundingCode', headerName: 'Funding code', flex: 0.8, minWidth: 168, cellRenderer: cell((r) => two(r.fundingCode ?? <span className="text-ink-500">Not recorded</span>, r.confPct == null ? undefined : `${r.confPct.toFixed(2)}% confirmation`)) },
    { field: 'vessel', headerName: 'Vessel', flex: 0.8, minWidth: 132, cellRenderer: cell((r) => r.vessel ? two(<span className="line-clamp-2 whitespace-normal leading-snug" title={r.vessel}>{r.vessel}</span>) : <span className="text-ink-500">Not recorded</span>) },
    { field: 'trade', headerName: 'Trade', flex: 0.6, minWidth: 124, cellRenderer: cell((r) => two(trades.has(r.trade)
      ? <Link to={`/trades/${r.trade}/5`} onClick={(e) => e.stopPropagation()} className="font-medium text-brand-700 hover:underline">{r.trade}</Link>
      : <span>{r.trade}</span>, <span title={tcText(r.tc)}>{tcText(r.tc)}</span>)) },
  ];
  return cols.filter((c): c is ColDef<Row> => !!c);
}

const toRows = (lcs: Lc[], m: Masters): Row[] => lcs.map((l) => ({
  ...l, bankShort: byRef(m.banks, l.bank)?.short ?? l.bank ?? 'Bank not known yet', supplierShort: byRef(m.suppliers, l.supplier)?.short ?? l.supplier,
}));

export default function LcRegisterPage() {
  const lcs = useLcs(); const masters = useMasters(); const trades = useTrades();
  const finView = useAccess('financing').canView;
  const exp = useExportView();
  const [status, setStatus] = useUrlParam('status', 'all');
  const [bank, setBank] = useUrlParam('bank', 'all');
  const [supplier, setSupplier] = useUrlParam('supplier', 'all');
  const [q, setQ] = useUrlParam('q');
  const [sel, setSel] = useState<Row | null>(null);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const tradeIds = useMemo(() => new Set((trades.data ?? []).map((t) => t.id)), [trades.data]);
  const cols = useMemo(() => columns(finView, tradeIds), [finView, tradeIds]);
  const all = useMemo(() => (lcs.data && masters.data ? toRows(lcs.data, masters.data) : []), [lcs.data, masters.data]);

  if (lcs.isPending || masters.isPending) return <PageSkeleton />;
  if (lcs.error || masters.error) return <ErrorState error={lcs.error ?? masters.error} onRetry={() => { void lcs.refetch(); void masters.refetch(); }} />;

  const needle = q.trim().toLowerCase();
  const rows = all.filter((r) => (status === 'all' || r.status === status) && (bank === 'all' || r.bank === bank) && (supplier === 'all' || r.supplier === supplier)
    && (!needle || `${r.no ?? ''} ${r.name ?? ''} ${r.supplierShort} ${r.bankShort} ${r.commodity} ${r.trade} ${r.vessel ?? ''}`.toLowerCase().includes(needle)));
  const counted = rows.filter((r) => !r.cancelled);
  const totalAmt = counted.reduce((s, r) => s + r.amount, 0), totalQty = counted.reduce((s, r) => s + r.qty, 0);
  const dropped = rows.length - counted.length;
  const pinned = rows.length ? [{ id: 'total', no: null, total: true, qty: totalQty, amount: totalAmt } as unknown as Row] : [];
  const banks = [...new Set(all.flatMap((r) => r.bank ?? []))].map((id) => ({ value: id, label: all.find((r) => r.bank === id)!.bankShort }));
  const suppliers = [...new Set(all.map((r) => r.supplier))].map((id) => ({ value: id, label: all.find((r) => r.supplier === id)!.supplierShort }));
  const filtered = status !== 'all' || bank !== 'all' || supplier !== 'all' || !!needle;
  const filters: Record<string, string> = Object.fromEntries(Object.entries({ status, bank, supplier, q: q.trim() }).filter(([, v]) => v && v !== 'all'));
  const exportExcel = () => exp.mutate(['lcs', filters], {
    onSuccess: (r) => { window.location.assign(r.url); notify('LC register exported to Excel', { description: `${plural(rows.length, 'row')}${filtered ? ', as filtered' : ''}. ${r.fileName}` }); },
    onError: notifyError,
  });
  const clear = () => { setStatus('all'); setBank('all'); setSupplier('all'); setQ(''); };

  const selects = (
    <>
      <div className="w-full sm:w-52"><Select label="LC status" value={status} onChange={setStatus} options={[{ value: 'all', label: all.length ? `All statuses (${all.length})` : 'All statuses' }, ...LC_STATUSES.map((s) => ({ value: s, label: all.length ? `${s} (${all.filter((r) => r.status === s).length})` : s }))]} /></div>
      <div className="w-full sm:w-36"><Select label="Bank" value={bank} onChange={setBank} options={[{ value: 'all', label: 'All banks' }, ...banks]} /></div>
      <div className="w-full sm:w-40"><Select label="Supplier" value={supplier} onChange={setSupplier} options={[{ value: 'all', label: 'All suppliers' }, ...suppliers]} /></div>
    </>
  );
  const activeFilters = [status, bank, supplier].filter((x) => x !== 'all').length;

  return (
    <>
      <PageHeader title="LC register" description="The LC application of every LC line that is linked to a trade, with its status. The LC number shows once the user records it after the bank issues the LC."
        actions={<Button icon="excel" busy={exp.isPending} onClick={exportExcel} disabled={!rows.length}>Export to Excel</Button>} />
      <Card>
        <Toolbar count={rows.length ? `${plural(counted.length, 'LC')}, ${usdM(totalAmt)}${dropped ? `, and ${dropped} cancelled` : ''}` : 'No LCs'}>
          <div className="flex w-full gap-2 sm:w-auto">
            <SearchBox value={q} onChange={setQ} label="Search LC, trade or vessel" className="min-w-0 flex-1 sm:w-72 sm:flex-none" />
            <Button className="sm:hidden" icon="filter" onClick={() => setFiltersOpen(true)}>Filters{activeFilters ? ` (${activeFilters})` : ''}</Button>
          </div>
          <div className="flex flex-wrap gap-3 max-sm:hidden">{selects}</div>
        </Toolbar>
        {all.length === 0 ? (
          <Empty icon="register" title="No LCs yet">An LC draft appears here when a line of the LC plan is linked to a trade and its bank is known.</Empty>
        ) : rows.length === 0 ? (
          <Empty icon="register" title="No LCs match these filters" action={<Button onClick={clear}>Show all LCs</Button>}>Try another status, bank or supplier, or clear the search.</Empty>
        ) : (
          <>
            {/* AG Grid keeps 150 px for the rows; without this a short list leaves a gap above the total. */}
            <div className="max-md:hidden [&_.ag-grid-scrolling-rows]:min-h-0!">
              <AgGridReact<Row> theme={theme} rowData={rows} columnDefs={cols} pinnedBottomRowData={pinned} domLayout="autoHeight"
                defaultColDef={{ sortable: true, resizable: true, suppressMovable: true }} getRowId={(p) => p.data.id}
                rowClass="cursor-pointer" getRowClass={(p) => (p.data?.total ? 'font-semibold cursor-default!' : p.data?.cancelled ? 'text-ink-500!' : undefined)}
                onRowClicked={(e) => { if (e.data && !e.data.total) setSel(e.data); }} suppressCellFocus={false} ensureDomOrder
                onCellKeyDown={(e) => { const k = (e.event as KeyboardEvent | undefined)?.key; if (k === 'Enter' && e.data && !e.data.total) setSel(e.data); }} />
            </div>
            <ul className="divide-y divide-line md:hidden">
              {rows.map((r) => (
                <li key={r.id}>
                  <button type="button" onClick={() => setSel(r)} className="block w-full px-5 py-3 text-left hover:bg-surface-2">
                    <span className="flex flex-wrap items-center gap-2">{r.no ? <Mono className="font-medium">{r.no}</Mono> : <span className="text-ink-500">Not issued yet</span>}<LcStatusBadge lc={r} className="ml-auto" /></span>
                    <span className="mt-1 block text-base">{[r.bankShort, r.supplierShort, r.commodity, `${fmt(r.qty)} MT`].filter(Boolean).join(', ')}</span>
                    <span className="num mt-1 flex items-center justify-between text-sm"><span className="font-medium">{usd(r.amount)}</span><span className="text-ink-600">{r.trade}, {tcText(r.tc)}</span></span>
                  </button>
                </li>
              ))}
              <li className="num flex justify-between bg-surface-2 px-5 py-3 text-base font-semibold"><span>Total</span><span>{usd(totalAmt)}</span></li>
            </ul>
          </>
        )}
      </Card>
      <Drawer open={filtersOpen} onOpenChange={setFiltersOpen} title="Filters" description="Choose which LCs the list shows."
        footer={<><Button onClick={() => { clear(); setFiltersOpen(false); }}>Show all LCs</Button><Button variant="primary" onClick={() => setFiltersOpen(false)}>{rows.length ? `Show ${plural(rows.length, 'LC')}` : 'No LCs match'}</Button></>}>
        <div className="space-y-4">{selects}</div>
      </Drawer>
      {sel && <LcDrawer key={sel.id} lc={sel} masters={masters.data} finView={finView} tradeExists={tradeIds.has(sel.trade)} onClose={() => setSel(null)} />}
    </>
  );
}
