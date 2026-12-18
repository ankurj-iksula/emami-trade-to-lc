// Purpose: small pieces shared by the Step 5 panels: the draft's field list worked out from the
// trade detail (same rule as the server), status tones, the source chip and the Excel download.
import { useMemo } from 'react';
import { byRef } from '@/api/domain';
import { swiftFields, termsFromFields, SOURCE_LABEL, type VesselRef } from '@/api/rules/lc';
import type { Pack, PackState, SourceTag, SwiftField, TradeDetail, Tone } from '@/api/types';
import { notify } from '@/components/ui/toast';
import { cn } from '@/lib/cn';
import { useWork } from '../context';

/** The vessel approved in step 3 (Q-S5-A04-2), or null. */
export function approvedVesselOf(t: TradeDetail): VesselRef | null {
  const n = t.nominations.find((x) => x.status === 'approved');
  return n ? { name: n.vesselName, imo: n.imo } : null;
}

/** The MT 700 field list of one draft, with the user's edits applied. */
export function useFields(pack: Pack): SwiftField[] {
  const { t, m } = useWork();
  return useMemo(() => {
    const bank = byRef(m.banks, pack.bank);
    const supplier = byRef(m.suppliers, t.supplier);
    if (pack.swift?.length) return pack.swift; // live mode: the server's own list, the one it checks on submit
    if (!bank || !supplier) return [];
    return swiftFields({ terms: termsFromFields(t.contractFields), contractNo: t.contractNo ?? null, pack, bank, supplier, banks: m.banks, vessel: approvedVesselOf(t) });
  }, [t, m, pack]);
}

/** The contract's expiry rule, shown beside the expiry date (Q-S5-F12-1). */
export function useExpiryRule(): string | null {
  const { t } = useWork();
  const f = t.contractFields.find((x) => x.key === 'expiryRule');
  return f && f.found !== false && f.value?.trim() ? f.value.trim() : null;
}

/** One tone per meaning (polish rule R6): only an issued LC is done; everything before it is in progress. */
export const STATE_TONE: Record<PackState, Tone> = {
  draft: 'neutral', submitted: 'info', approved: 'info', sent: 'info', issued: 'ok', onHold: 'warn', cancelled: 'neutral',
};

/** Where a value comes from. One quiet style for every source; only a value typed on the draft is
 *  marked, because the approver should look at it. */
export function SourceChip({ source }: { source: SourceTag }) {
  return (
    <span className={cn('inline-flex h-6 items-center whitespace-nowrap rounded-md border px-2 text-xs font-medium',
      source === 'user' ? 'border-warn-line bg-warn-soft text-warn' : 'border-line bg-surface-2 text-ink-600')}>{SOURCE_LABEL[source]}</span>
  );
}

/** Hands an exported Excel file to the browser and confirms it. */
export function exported(r: { fileName: string; url: string }) {
  window.location.assign(r.url);
  notify('Excel file ready', { description: r.fileName });
}
