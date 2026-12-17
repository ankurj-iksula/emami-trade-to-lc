// Purpose: the LC register: every LC draft and LC made for a trade, with its status (Draft,
// Submitted for approval, Approved, Sent to bank, Issued, Q13), bank, supplier, amount and the LC
// number once the user records it (Q12). Desktop shows an AG Grid with sortable columns and a pinned
// total row; phones show cards. A row opens the LC detail in a drawer. Filters are kept in the URL.
// Funding code and confirmation cost show only to users who may view financing; the API sends null
// to everyone else (Q-S6-A06-1). Export to Excel holds the rows shown, with the filters applied.
// Scope: read-only. Maturity and payment are not in the build (P-M27).
import { useMemo, useState, type ReactNode } from 'react';
import { Link } from 'react-router';
import { AgGridReact } from 'ag-grid-react';
import { CellStyleModule, ClientSideRowModelModule, ModuleRegistry, PinnedRowModule, RowStyleModule, themeQuartz, ValidationModule, type ColDef, type ICellRendererParams } from 'ag-grid-community';
import { API_MODE, useAccess, useExportView, useLcs, useMasters, useTrades } from '@/api';
import type { Lc, Masters } from '@/api/types';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Badge, Empty, ErrorState, Mono, PageSkeleton } from '@/components/ui/display';
import { Select } from '@/components/ui/form';
import { PageHeader } from '@/components/layout/AppShell';
import { notify, notifyError } from '@/components/ui/toast';
import { fmt, plural, usd, usdM, when } from '@/lib/format';
import { SearchBox, Toolbar, useUrlParam } from '@/features/admin/shared';
import { LC_STATUSES, LcDrawer, STATUS_TONE } from './LcDrawer';

// Only the grid features this page uses, to keep the bundle small. ValidationModule reports a
// missing module in development and is dropped from the production build.
ModuleRegistry.registerModules([ClientSideRowModelModule, PinnedRowModule, RowStyleModule, CellStyleModule, ...(import.meta.env.DEV ? [ValidationModule] : [])]);

const theme = themeQuartz.withParams({
  fontFamily: 'var(--font-sans)', fontSize: 14, headerFontSize: 13, headerFontWeight: 500,
  foregroundColor: 'var(--color-ink-950)', headerTextColor: 'var(--color-ink-600)', backgroundColor: 'var(--color-surface)',
  chromeBackgroundColor: 'var(--color-surface-2)', borderColor: 'var(--color-line)', accentColor: 'var(--color-brand-600)',
  rowHeight: 52, headerHeight: 40, wrapperBorder: false, wrapperBorderRadius: 0, cellHorizontalPadding: 12,
});

type Row = Lc & { bankShort: string; supplierShort: string; total?: boolean };
const cell = (fn: (r: Row) => ReactNode) => (p: ICellRendererParams<Row>) => (p.data ? (p.data.total ? null : fn(p.data)) : null);

function columns(finView: boolean, trades: Set<string>): ColDef<Row>[] {
  const cols: (ColDef<Row> | false)[] = [
    { field: 'no', headerName: 'LC number', minWidth: 160, flex: 1.3, cellRenderer: (p: ICellRendererParams<Row>) => p.data?.total ? <strong>Total</strong> : p.value ? <Mono className="font-medium">{p.value}</Mono> : <span className="text-ink-500">Not issued yet</span> },
    { field: 'issued', headerName: 'Issued', flex: 1, minWidth: 112, valueFormatter: (p) => (p.data?.total ? '' : p.value ? when(p.value) : ''), comparator: (a: string | null, b: string | null) => (a ? Date.parse(a) : 0) - (b ? Date.parse(b) : 0) },
    { field: 'status', headerName: 'Status', flex: 1.3, minWidth: 170, cellRenderer: cell((r) => <Badge tone={STATUS_TONE[r.status]}>{r.status}</Badge>) },
    { field: 'bankShort', headerName: 'Bank', flex: 0.8, minWidth: 80 },
    { field: 'supplierShort', headerName: 'Supplier', flex: 1, minWidth: 100 },
    { field: 'commodity', headerName: 'Commodity', flex: 0.9, minWidth: 100 },
    { field: 'qty', headerName: 'Qty (MT)', type: 'rightAligned', flex: 1, minWidth: 100, valueFormatter: (p) => (p.value == null ? '' : fmt(p.value)), cellClass: 'num' },
    { field: 'amount', headerName: 'Amount (USD)', type: 'rightAligned', flex: 1.1, minWidth: 130, valueFormatter: (p) => (p.value == null ? '' : fmt(p.value)), cellClass: 'num font-medium' },
    { field: 'tenorDays', headerName: 'Tenor', flex: 0.8, minWidth: 90, valueFormatter: (p) => (p.data?.total || p.value == null ? '' : `${p.value} days`) },
    finView && { field: 'fundingCode', headerName: 'Funding code', flex: 1.2, minWidth: 150, valueFormatter: (p) => (p.data?.total ? '' : p.value ?? 'Not recorded') },
    finView && { field: 'confPct', headerName: 'Confirmation cost', type: 'rightAligned', flex: 1, minWidth: 140, valueFormatter: (p) => (p.data?.total || p.value == null ? '' : `${Number(p.value).toFixed(2)}%`), cellClass: 'num' },
    { field: 'vessel', headerName: 'Vessel', flex: 1.1, minWidth: 130, valueFormatter: (p) => (p.data?.total ? '' : p.value ?? 'Not recorded') },
    { field: 'trade', headerName: 'Trade', flex: 0.8, minWidth: 80, cellRenderer: cell((r) => (trades.has(r.trade)
      ? <Link to={`/trades/${r.trade}/5`} onClick={(e) => e.stopPropagation()} className="font-medium text-brand-700 hover:underline">{r.trade}</Link>
      : <span>{r.trade}</span>)) },
  ];
  return cols.filter((c): c is ColDef<Row> => !!c);
}

const toRows = (lcs: Lc[], m: Masters): Row[] => lcs.map((l) => ({
  ...l, bankShort: m.banks.find((b) => b.id === l.bank)?.short ?? l.bank, supplierShort: m.suppliers.find((s) => s.id === l.supplier)?.short ?? l.supplier,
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
  const tradeIds = useMemo(() => new Set((trades.data ?? []).map((t) => t.id)), [trades.data]);
  const cols = useMemo(() => columns(finView, tradeIds), [finView, tradeIds]);
  const all = useMemo(() => (lcs.data && masters.data ? toRows(lcs.data, masters.data) : []), [lcs.data, masters.data]);

  if (lcs.isPending || masters.isPending) return <PageSkeleton />;
  if (lcs.error || masters.error) return <ErrorState error={lcs.error ?? masters.error} onRetry={() => { void lcs.refetch(); void masters.refetch(); }} />;

  const needle = q.trim().toLowerCase();
  const rows = all.filter((r) => (status === 'all' || r.status === status) && (bank === 'all' || r.bank === bank) && (supplier === 'all' || r.supplier === supplier)
    && (!needle || `${r.no ?? ''} ${r.supplierShort} ${r.bankShort} ${r.commodity} ${r.trade} ${r.vessel ?? ''}`.toLowerCase().includes(needle)));
  const totalAmt = rows.reduce((s, r) => s + r.amount, 0), totalQty = rows.reduce((s, r) => s + r.qty, 0);
  const pinned = rows.length ? [{ id: 'total', no: null, total: true, qty: totalQty, amount: totalAmt } as unknown as Row] : [];
  const banks = [...new Set(all.map((r) => r.bank))].map((id) => ({ value: id, label: all.find((r) => r.bank === id)!.bankShort }));
  const suppliers = [...new Set(all.map((r) => r.supplier))].map((id) => ({ value: id, label: all.find((r) => r.supplier === id)!.supplierShort }));
  const filtered = status !== 'all' || bank !== 'all' || supplier !== 'all' || !!needle;
  const filters: Record<string, string> = Object.fromEntries(Object.entries({ status, bank, supplier, q: q.trim() }).filter(([, v]) => v && v !== 'all'));
  const exportExcel = () => exp.mutate(['lcs', filters], {
    onSuccess: (r) => { if (API_MODE === 'live') window.location.assign(r.url); notify('LC register exported to Excel', { description: `${plural(rows.length, 'row')}${filtered ? ', as filtered' : ''}. ${r.fileName}` }); },
    onError: notifyError,
  });
  const clear = () => { setStatus('all'); setBank('all'); setSupplier('all'); setQ(''); };

  return (
    <>
      <PageHeader title="LC register" description="Every LC draft and LC made for a trade in step 5, with its status. The LC number shows once the user records it after the bank issues the LC."
        actions={<Button icon="excel" busy={exp.isPending} onClick={exportExcel} disabled={!rows.length}>Export to Excel</Button>} />
      <Card>
        <Toolbar count={`${plural(rows.length, 'LC')}, ${usdM(totalAmt)}`}>
          <div className="w-full sm:w-52"><Select label="LC status" value={status} onChange={setStatus} options={[{ value: 'all', label: `All statuses (${all.length})` }, ...LC_STATUSES.map((s) => ({ value: s, label: `${s} (${all.filter((r) => r.status === s).length})` }))]} /></div>
          <div className="w-full sm:w-36"><Select label="Bank" value={bank} onChange={setBank} options={[{ value: 'all', label: 'All banks' }, ...banks]} /></div>
          <div className="w-full sm:w-40"><Select label="Supplier" value={supplier} onChange={setSupplier} options={[{ value: 'all', label: 'All suppliers' }, ...suppliers]} /></div>
          <SearchBox value={q} onChange={setQ} label="Search LC, trade or vessel" />
        </Toolbar>
        {all.length === 0 ? (
          <Empty icon="register" title="No LCs yet">LC drafts appear here when they are made in step 5 of a trade.</Empty>
        ) : rows.length === 0 ? (
          <Empty icon="register" title="No LCs match these filters" action={<Button onClick={clear}>Show all LCs</Button>}>Try another status, bank or supplier, or clear the search.</Empty>
        ) : (
          <>
            <div className="max-md:hidden">
              <AgGridReact<Row> theme={theme} rowData={rows} columnDefs={cols} pinnedBottomRowData={pinned} domLayout="autoHeight"
                defaultColDef={{ sortable: true, resizable: true, suppressMovable: true }} getRowId={(p) => p.data.id}
                rowClass="cursor-pointer" getRowClass={(p) => (p.data?.total ? 'font-semibold !cursor-default' : undefined)}
                onRowClicked={(e) => { if (e.data && !e.data.total) setSel(e.data); }} suppressCellFocus={false} ensureDomOrder
                onCellKeyDown={(e) => { const k = (e.event as KeyboardEvent | undefined)?.key; if (k === 'Enter' && e.data && !e.data.total) setSel(e.data); }} />
            </div>
            <ul className="divide-y divide-line md:hidden">
              {rows.map((r) => (
                <li key={r.id}>
                  <button type="button" onClick={() => setSel(r)} className="block w-full px-4 py-3 text-left hover:bg-surface-2">
                    <span className="flex flex-wrap items-center gap-2">{r.no ? <Mono className="font-medium">{r.no}</Mono> : <span className="text-ink-500">Not issued yet</span>}<Badge tone={STATUS_TONE[r.status]} className="ml-auto">{r.status}</Badge></span>
                    <span className="mt-1 block text-base">{r.bankShort}, {r.supplierShort}, {r.commodity}, {fmt(r.qty)} MT</span>
                    <span className="num mt-1 flex items-center justify-between text-sm"><span className="font-medium">{usd(r.amount)}</span><span className="text-ink-600">Trade {r.trade}</span></span>
                  </button>
                </li>
              ))}
              <li className="num flex justify-between bg-surface-2 px-4 py-3 text-base font-semibold"><span>Total</span><span>{usd(totalAmt)}</span></li>
            </ul>
          </>
        )}
      </Card>
      {sel && <LcDrawer key={sel.id} lc={sel} masters={masters.data} finView={finView} tradeExists={tradeIds.has(sel.trade)} onClose={() => setSel(null)} />}
    </>
  );
}
