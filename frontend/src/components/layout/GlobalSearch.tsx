// Purpose: one search box for trades, contracts, LC numbers, vessels and suppliers.
// Press "/" anywhere to focus it. Results open the matching screen.
import { useEffect, useMemo, useRef } from 'react';
import { useNavigate } from 'react-router';
import { Autocomplete } from '@base-ui/react/autocomplete';
import { useLcs, useMasters, useTrades } from '@/api';
import { byRef } from '@/api/domain';
import { tcText } from '@/features/trades/TradeRef';
import { Icon } from '../ui/Icon';
import { Kbd } from '../ui/display';

interface Hit { id: string; label: string; sub: string; to: string; kind: string; hay: string }

function useIndex(): Hit[] {
  const trades = useTrades().data ?? [];
  const lcs = useLcs().data ?? [];
  const m = useMasters().data;
  return useMemo(() => {
    if (!m) return [];
    const sup = (id: string) => byRef(m.suppliers, id);
    const out: Hit[] = trades.map((t) => {
      // The server gives the names of the vessels in play; the test data gives the IMO number.
      const v = m.vessels.find((x) => x.imo === t.vessel || x.name === t.vessel);
      const vessel = v?.name ?? t.vessel;
      return { id: 't' + t.id, kind: 'Trade', label: `${t.id} ${sup(t.supplier)?.short ?? ''}`, sub: `${tcText(t.tc)}${t.contractNo ? ', contract ' + t.contractNo : ''}${vessel ? ', ' + vessel : ''}`, to: `/trades/${t.id}`, hay: [t.id, t.tc, t.contractNo, sup(t.supplier)?.name ?? t.supplier, vessel, v?.imo].join(' ') };
    });
    lcs.forEach((l) => out.push({ id: 'l' + l.id, kind: 'LC', label: l.no ? `LC ${l.no}` : `LC draft${l.name ? ` ${l.name}` : ''}, ${l.trade}`, sub: `${l.no ? `${l.trade}, ` : ''}${tcText(l.tc)}, USD ${l.amount.toLocaleString('en-US')}, ${l.cancelled ? 'Cancelled' : l.onHold ? 'On hold' : l.status}`, to: `/lcs?q=${encodeURIComponent(l.no ?? l.trade)}`, hay: [l.no, l.name, l.trade, l.tc, sup(l.supplier)?.name].join(' ') }));
    m.vessels.forEach((v) => out.push({ id: 'v' + v.imo, kind: 'Vessel', label: v.name, sub: `IMO ${v.imo}, ${v.flag}`, to: `/admin/vessels?q=${v.imo}`, hay: `${v.name} ${v.imo}` }));
    m.suppliers.forEach((s) => out.push({ id: 's' + s.id, kind: 'Supplier', label: s.name, sub: `${s.country}, ${s.trades} trades`, to: `/trades?supplier=${s.id}`, hay: s.name }));
    return out;
  }, [trades, lcs, m]);
}

export function GlobalSearch() {
  const items = useIndex();
  const nav = useNavigate();
  const input = useRef<HTMLInputElement>(null);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement;
      if (e.key === '/' && !/INPUT|TEXTAREA|SELECT/.test(el.tagName) && !el.isContentEditable) { e.preventDefault(); input.current?.focus(); }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);
  return (
    <Autocomplete.Root items={items} itemToStringValue={(h: Hit) => h.hay + ' ' + h.label} limit={8}>
      <div className="relative w-full max-w-xl">
        <Icon name="search" className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-ink-500" />
        <Autocomplete.Input ref={input} aria-label="Search trades, contracts, LC numbers, vessels and suppliers" placeholder="Search trades, LCs, vessels"
          className="h-9 w-full rounded-md border border-line bg-surface-2 pl-9 pr-10 text-base placeholder:text-ink-500 hover:border-line-strong focus:border-brand-500 focus:bg-surface focus:outline-none focus:ring-3 focus:ring-brand-100" />
        <span className="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 max-sm:hidden"><Kbd>/</Kbd></span>
      </div>
      <Autocomplete.Portal>
        <Autocomplete.Positioner sideOffset={6} className="z-50 outline-none">
          <Autocomplete.Popup className="w-(--anchor-width) max-w-(--available-width) rounded-lg border border-line bg-surface p-1 shadow-(--shadow-pop)">
            <Autocomplete.Empty><div className="px-3 py-4 text-base text-ink-600">No trade, LC, vessel or supplier matches. Try a TC or LC number.</div></Autocomplete.Empty>
            <Autocomplete.List className="max-h-[min(24rem,var(--available-height))] overflow-y-auto">
              {(h: Hit) => (
                <Autocomplete.Item key={h.id} value={h} onClick={() => nav(h.to)}
                  className="flex cursor-default items-center gap-3 rounded-md px-3 py-2 outline-none select-none data-highlighted:bg-brand-50">
                  <span className="w-16 shrink-0 text-xs font-medium text-ink-500">{h.kind}</span>
                  <span className="min-w-0"><span className="block truncate text-base font-medium">{h.label}</span><span className="block truncate text-sm text-ink-600">{h.sub}</span></span>
                </Autocomplete.Item>
              )}
            </Autocomplete.List>
          </Autocomplete.Popup>
        </Autocomplete.Positioner>
      </Autocomplete.Portal>
    </Autocomplete.Root>
  );
}
