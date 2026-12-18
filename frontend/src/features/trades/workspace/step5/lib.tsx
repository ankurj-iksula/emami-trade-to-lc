// Purpose: small pieces shared by the Step 5 panels: what the declarations of an LC application
// still need, status tones, the source chip and the Excel download.
import { packStatus, SOURCE_LABEL } from '@/api/rules/lc';
import type { Pack, PackState, SourceTag, Tone } from '@/api/types';
import { notify } from '@/components/ui/toast';
import { cn } from '@/lib/cn';
import { useWork } from '../context';

/** The contract's expiry rule, shown beside the expiry date (Q-S5-F12-1). */
export function useExpiryRule(): string | null {
  const { t } = useWork();
  const f = t.contractFields.find((x) => x.key === 'expiryRule');
  return f && f.found !== false && f.value?.trim() ? f.value.trim() : null;
}

/** Names of the FEMA form values still empty, as the user reads them. */
export const femaName = (key: string) => { const s = key.replace(/_/g, ' '); return s.charAt(0).toUpperCase() + s.slice(1); };
export const femaGaps = (p: Pack) => Object.entries(p.declarations.femaValues).filter(([, v]) => !v.trim()).map(([k]) => k);
/** How many of the four declarations are still open. */
export const openDeclarations = (p: Pack) => {
  const d = p.declarations;
  return [d.fema && !femaGaps(p).length, !!d.ogl?.trim(), d.insuranceValue != null && d.insuranceValue > 0, !!d.policyFileId].filter((ok) => !ok).length;
};

/** One tone per meaning (polish rule R6): only an issued LC is done; everything before it is in progress. */
const STATE_TONE: Record<PackState, Tone> = { draft: 'neutral', documents: 'info', submitted: 'info', approved: 'info', given: 'info', issued: 'ok' };
export const packTone = (p: Pick<Pack, 'state'>): Tone => STATE_TONE[p.state] ?? 'neutral';
export { packStatus };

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
