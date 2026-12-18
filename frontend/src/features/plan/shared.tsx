// Purpose: the words and small pieces every LC plan screen shares: the state of an LC line, its bank,
// supplier, vessel and payment as text.
// Scope: decisions D31 to D34, D36.
import { byRef } from '@/api/domain';
import type { LineState, Masters, PartKey, Payment, PlanLine, Tone } from '@/api/types';
import { StateText } from '@/components/ui/display';
import { money } from '@/lib/format';

export const PARTS: [PartKey, string][] = [['conf', 'Confirmation'], ['interim', 'Interim funding'], ['ra', 'RA funding']];

/** "vessel", "vessel and quantity", "vessel, quantity and rate". */
export const andList = (a: string[]) => (a.length < 2 ? a.join('') : `${a.slice(0, -1).join(', ')} and ${a[a.length - 1]}`);

const STATE: Record<LineState, [Tone, string]> = {
  free: ['warn', 'Not linked'], missing: ['neutral', 'Waiting for more details'], quote: ['info', 'Waiting for finance quote'],
  goAhead: ['warn', 'Needs finance go-ahead'], ready: ['ok', 'Ready for LC'], given: ['ok', 'Given to bank'], issued: ['ok', 'LC issued'], cad: ['neutral', 'No LC needed'],
};
/** A state this build does not know shows as "In progress", never as a blank. */
export const lineState = (l: Pick<PlanLine, 'state' | 'waitingFor'>): [Tone, string] =>
  l.state === 'missing' && l.waitingFor.length ? ['neutral', `Waiting for ${andList(l.waitingFor)}`] : STATE[l.state] ?? ['neutral', 'In progress'];
export function LineStateText({ line, className }: { line: PlanLine; className?: string }) {
  const [tone, text] = lineState(line);
  return <StateText tone={tone} className={className}>{text}</StateText>;
}

/** A CAD line needs no LC, no quote and no LC application. */
export const needsLc = (l: Pick<PlanLine, 'state' | 'payment'>) => l.state !== 'cad' && l.payment.kind !== 'cad';

/** A name from the master, or the name as the plan wrote it. */
export const bankName = (m: Masters, l: Pick<PlanLine, 'bank' | 'bankText'>, short = false) => {
  const b = byRef(m.banks, l.bank);
  return (b && (short ? b.short || b.name : b.name)) || l.bankText || 'Bank not known yet';
};
export const supplierName = (m: Masters, l: Pick<PlanLine, 'supplier' | 'supplierText'>, short = false) => {
  const s = byRef(m.suppliers, l.supplier);
  return (s && (short ? s.short || s.name : s.name)) || l.supplierText || 'Supplier not known yet';
};
export const commodityName = (m: Masters, l: Pick<PlanLine, 'commodity' | 'commodityText'>) => byRef(m.commodities, l.commodity)?.code || l.commodityText || '';

export const lineValue = (l: Pick<PlanLine, 'value' | 'currency'>) => (l.value == null ? 'Not known yet' : money(l.value, l.currency));
export const payText = (p: Payment) => p.text || 'Not known yet';
export const qtyText = (n: number | null) => (n == null ? 'Not known yet' : `${n.toLocaleString('en-US')} MT`);
