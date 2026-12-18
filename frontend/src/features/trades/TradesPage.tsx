// Purpose: all trades, or one step's queue (?step=N), with search, supplier filter and sorting.
// Each row shows whether the TC is confirmed, where the trade is in the five steps and what happens
// next. "Upload contract" starts a contract-only trade; "Export to Excel" writes the rows shown.
// Scope: BRD S1-W07, S2-W07, P-M10, P-M19, S6-A06; defaults Q-P-M10-1.
import { useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router';
import { useAccess, useMasters, useTrades, useUpload } from '@/api';
import { byRef, STEP_NAMES, tradeValue } from '@/api/domain';
import type { StepNo, Trade } from '@/api/types';
import { PageHeader } from '@/components/layout/AppShell';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Empty, ErrorState, PageSkeleton, StateText } from '@/components/ui/display';
import { FileButton } from '@/components/ui/files';
import { Input, Segmented, Select } from '@/components/ui/form';
import { Icon } from '@/components/ui/Icon';
import { Table, TBody, Td, Th, THead, Tr } from '@/components/ui/table';
import { notify, notifyError } from '@/components/ui/toast';
import { Toolbar } from '@/features/admin/shared';
import { activeFilters, useExcelExport } from '@/features/mis/excel';
import { cn } from '@/lib/cn';
import { fmt, plural, usdM } from '@/lib/format';
import { tcText, TradeRef } from './TradeRef';

export function StepTrack({ t }: { t: Trade }) {
  return (
    <span className="inline-flex items-center gap-1" aria-label={`Step ${t.current} of 5, ${STEP_NAMES[t.current]}`}>
      {([1, 2, 3, 4, 5] as StepNo[]).map((s) => {
        const st = t.status[s];
        return <span key={s} title={`${s}. ${STEP_NAMES[s]}`} className={cn('h-1.5 w-5 rounded-full', st === 'done' ? 'bg-ok' : st === 'active' ? 'bg-brand-600' : st === 'waiting' ? 'bg-warn-dot' : 'bg-line-strong')} />;
      })}
    </span>
  );
}

type SortKey = 'id' | 'value' | 'step';

/** Whether the trade confirmation is confirmed (S1-W07). A contract-only trade has none. */
function TcState({ t }: { t: Trade }) {
  if (t.status[1] === 'skipped') return <StateText tone="neutral" className="whitespace-nowrap">No TC</StateText>;
  return t.status[1] === 'done' ? <StateText tone="ok" className="whitespace-nowrap">Confirmed</StateText> : <StateText tone="warn" className="whitespace-nowrap">Not confirmed</StateText>;
}

export function TradesPage() {
  const trades = useTrades();
  const m = useMasters().data;
  const nav = useNavigate();
  const [sp, setSp] = useSearchParams();
  const step = Number(sp.get('step')) as StepNo | 0;
  const supplier = sp.get('supplier') ?? 'all';
  const [q, setQ] = useState('');
  const [view, setView] = useState('open');
  const [sort, setSort] = useState<{ k: SortKey; dir: 'asc' | 'desc' }>({ k: 'step', dir: 'desc' });
  const mailbox = useAccess('mailbox');
  const up = useUpload();
  const excel = useExcelExport();
  if (trades.isPending || !m) return <PageSkeleton />;
  if (trades.isError) return <ErrorState error={trades.error} onRetry={() => trades.refetch()} />;
  const sup = (id: string) => byRef(m.suppliers, id);
  const com = (id: string) => byRef(m.commodities, id);
  const set = (k: string, v: string | null) => setSp((p) => { if (v && v !== 'all') p.set(k, v); else p.delete(k); return p; }, { replace: true, preventScrollReset: true });
  const isWaiting = (t: Trade) => t.status[t.current] === 'waiting';
  const inScope = trades.data.filter((t) => (!step || t.current === step) && (supplier === 'all' || t.supplier === supplier));
  let list = inScope;
  if (view === 'mine') list = list.filter((t) => t.needsMe);
  if (view === 'waiting') list = list.filter(isWaiting);
  if (q) list = list.filter((t) => [t.id, t.tc, t.contractNo, sup(t.supplier)?.name ?? t.supplier, t.broker].join(' ').toLowerCase().includes(q.toLowerCase()));
  const val = (t: Trade) => (sort.k === 'id' ? t.id : sort.k === 'value' ? tradeValue(t) : t.current);
  list = [...list].sort((a, b) => (val(a) > val(b) ? 1 : -1) * (sort.dir === 'asc' ? 1 : -1));
  const toggle = (k: SortKey) => setSort((s) => ({ k, dir: s.k === k && s.dir === 'desc' ? 'asc' : 'desc' }));
  const total = list.reduce((s, t) => s + tradeValue(t), 0);
  return (
    <>
      <PageHeader title={step ? `Step ${step}: ${STEP_NAMES[step]}` : 'All trades'}
        description={step ? `Trades now at ${STEP_NAMES[step].toLowerCase()}. ${plural(list.length, 'trade')}, ${usdM(total)} in value.` : `Every trade from trade confirmation to LC. ${plural(list.length, 'trade')}, ${usdM(total)} in value.`}
        actions={<>
          <Button icon="excel" busy={excel.busyView === 'trades'} disabled={!list.length} onClick={() => excel.run('trades', activeFilters({ step: step ? String(step) : undefined, supplier, view: view === 'open' ? undefined : view, q }), list.length)}>Export to Excel</Button>
          {mailbox.canEdit && <FileButton busy={up.isPending} onFile={(f) => up.mutate([f, 'sales_contract', undefined], {
            onSuccess: (mail) => { notify('Contract uploaded', { description: mail.trade ? `Contract-only trade ${mail.trade} started. Review the contract lines.` : 'The contract is in the mailbox.' }); if (mail.trade) nav(`/trades/${mail.trade}/2`); },
            onError: notifyError,
          })}>Upload contract</FileButton>}
        </>} />
      <Card className="max-md:border-0 max-md:bg-transparent max-md:shadow-none max-md:[&>div:first-child]:px-0 max-md:[&_tbody]:px-0">
        <Toolbar>
          <div className="relative w-full sm:w-64"><Icon name="search" className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-ink-500" /><Input aria-label="Search trades" placeholder="Trade, TC, contract or broker" value={q} onChange={(e) => setQ(e.target.value)} className="pl-9" /></div>
          <Segmented label="Show" value={view} onChange={setView} options={[{ value: 'open', label: 'All', count: inScope.length }, { value: 'mine', label: 'Needs me', count: inScope.filter((t) => t.needsMe).length }, { value: 'waiting', label: 'Waiting on others', count: inScope.filter(isWaiting).length }]} />
          <Select label="Step" className="w-48 max-sm:w-full" value={String(step || 'all')} onChange={(v) => set('step', v)} options={[{ value: 'all', label: 'All steps' }, ...([1, 2, 3, 4, 5] as StepNo[]).map((s) => ({ value: String(s), label: `${s}. ${STEP_NAMES[s]}` }))]} />
          <Select label="Supplier" className="w-48 max-sm:w-full" value={supplier} onChange={(v) => set('supplier', v)} options={[{ value: 'all', label: 'All suppliers' }, ...m.suppliers.map((s) => ({ value: s.id, label: s.name }))]} />
        </Toolbar>
        {trades.data.length === 0 ? <Empty icon="trades" title="No trades yet">A trade starts when a trade confirmation is processed in the mailbox or a contract is uploaded. Add the suppliers and commodities first in Admin, Masters.</Empty>
        : list.length === 0 ? <Empty icon="trades" title="No trades match these filters" action={<Button onClick={() => { setSp({}, { replace: true }); setQ(''); setView('open'); }}>Clear all filters</Button>}>Try another step or supplier.</Empty> : (
          <Table label="Trades">
            <THead>
              <Th sort={sort.k === 'id' ? sort.dir : null} onSort={() => toggle('id')}>Trade</Th><Th>TC status</Th><Th>Supplier and commodity</Th>
              <Th num sort={sort.k === 'value' ? sort.dir : null} onSort={() => toggle('value')}>Value and quantity</Th>
              <Th sort={sort.k === 'step' ? sort.dir : null} onSort={() => toggle('step')}>Progress</Th><Th>Next action and owner</Th>
            </THead>
            <TBody>
              {list.map((t) => (
                <Tr key={t.id} className="max-md:bg-surface" onClick={() => nav(`/trades/${t.id}/${t.current}`)} tabIndex={0} onKeyDown={(e) => e.key === 'Enter' && nav(`/trades/${t.id}/${t.current}`)}>
                  <Td label="Trade"><span className="min-w-0"><TradeRef id={t.id} tc={tcText(t.tc)} />{t.contractNo && <span className="block max-w-[11rem] truncate text-sm text-ink-500" title={`Contract ${t.contractNo}`}>Contract {t.contractNo}</span>}</span></Td>
                  <Td label="TC"><TcState t={t} /></Td>
                  <Td label="Supplier"><span className="min-w-0"><span className="block md:whitespace-nowrap">{sup(t.supplier)?.name ?? (t.supplier || 'Supplier not found')}</span><span className="block text-sm text-ink-500" title={com(t.commodity)?.name}>{[com(t.commodity)?.code || com(t.commodity)?.name || t.commodity, t.origin].filter(Boolean).join(', ') || 'Commodity not found'}</span></span></Td>
                  <Td label="Value" num className="whitespace-nowrap"><span><span className="block">{tradeValue(t) ? usdM(tradeValue(t)) : <span className="text-ink-500">Not found yet</span>}</span><span className="block text-sm text-ink-500">{t.qty ? `${fmt(t.qty)} MT` : 'Quantity not found yet'}</span></span></Td>
                  <Td label="Progress"><span className="whitespace-nowrap"><StepTrack t={t} /><span className="block text-sm text-ink-500">{t.current}. {STEP_NAMES[t.current]}</span></span></Td>
                  <Td label="Next"><span className="flex min-w-0 items-start gap-2">
                    <span className={cn('mt-2 size-1.5 shrink-0 rounded-full', t.needsMe && 'bg-brand-600')} title={t.needsMe ? 'Needs you' : undefined} />
                    <span className="min-w-0"><span className={cn('block', !t.needsMe && 'text-ink-600')}>{t.needsMe && <span className="sr-only">Needs you. </span>}{t.next}</span><span className="block text-sm text-ink-500">{t.owner || 'Not assigned'}</span></span>
                  </span></Td>
                </Tr>
              ))}
            </TBody>
          </Table>
        )}
      </Card>
    </>
  );
}
