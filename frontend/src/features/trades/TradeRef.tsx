// Purpose: how a trade is named on every screen: its trade ID together with the broker's TC number,
// so a user can find it by either one. A list row that holds only the ID gets the number from the
// trades list.
import { useTrades } from '@/api';
import type { Trade } from '@/api/types';
import { cn } from '@/lib/cn';

/** "TC 4471", or "No TC number" for a trade that started from a contract or whose TC gave none. */
export const tcText = (tc: string | null | undefined) => (tc?.trim() ? `TC ${tc.trim().replace(/^TC\s+/i, '')}` : 'No TC number');
/** "T-12, TC 4471" for one line of text. */
export const tradeText = (t: Pick<Trade, 'id' | 'tc'>) => `${t.id}, ${t.tc?.trim() ? tcText(t.tc) : 'no TC number'}`;

/** Looks a trade ID up in the trades list. While the list loads, or when the user may not see trades,
 *  the ID stands alone. */
export function useTradeNames() {
  const trades = useTrades().data ?? [];
  const find = (id: string | null | undefined) => trades.find((t) => t.id === id);
  return {
    /** "T-12, TC 4471". Text that is not a trade ID comes back as it is. */
    text: (id: string) => { const t = find(id); return t ? tradeText(t) : id; },
    /** The TC number as shown, or undefined when the ID is not in the list. */
    tc: (id: string | null | undefined) => { const t = find(id); return t && tcText(t.tc); },
  };
}

/** The trade ID with the TC number under it, for a table cell. */
export function TradeRef({ id, tc, className }: { id: string; tc?: string; className?: string }) {
  return (
    <span className={cn('block min-w-0', className)}>
      <span className="block font-medium text-ink-950">{id}</span>
      {tc && <span className="block max-w-[11rem] truncate text-sm font-normal text-ink-500" title={tc}>{tc}</span>}
    </span>
  );
}
