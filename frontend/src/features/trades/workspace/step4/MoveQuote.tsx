// Purpose: gives the approved funding quote of one LC line to another line, of this trade or of another one. The first
// line then has no quote. When supplier, LC bank, amount, payment or commodity differ from what finance approved, the
// user sees each difference and decides.
// Roles: Trade, Treasury and Finance. Until the LC application is given to the bank. Scope: decision D42.
import { useState } from 'react';
import { usePlan } from '@/api';
import type { PlanLine } from '@/api/types';
import { Button } from '@/components/ui/Button';
import { Badge, Callout, Empty } from '@/components/ui/display';
import { Drawer, FooterError } from '@/components/ui/overlay';
import { notify } from '@/components/ui/toast';
import { SearchBox } from '@/features/admin/shared';
import { bankName, lineValue, needsLc, payText, qtyText, supplierName } from '@/features/plan/shared';
import { useFit } from '@/features/plan/useFit';
import { when } from '@/lib/format';
import { useWork } from '../context';

export function MoveQuote({ l, onClose }: { l: PlanLine; onClose: () => void }) {
  const { t, m } = useWork();
  const plan = usePlan();
  const fit = useFit();
  const [open, setOpen] = useState(true);
  const [to, setTo] = useState('');
  const [find, setFind] = useState('');
  const [tried, setTried] = useState(false);
  const close = () => { setOpen(false); setTimeout(onClose, 300); };
  // A line that has its own approved quote, or is with the bank, cannot take another one. This trade comes first.
  const all = (plan.data?.lines ?? []).filter((x) => x.id !== l.id && x.trade && !x.locked && needsLc(x) && !x.quote?.goAhead)
    .sort((a, b) => Number(b.trade === t.id) - Number(a.trade === t.id) || Number(b.supplier === l.supplier) - Number(a.supplier === l.supplier) || Number(b.bank === l.bank) - Number(a.bank === l.bank));
  const needle = find.trim().toLowerCase();
  const rows = all.filter((x) => !needle || [x.name, x.tradeName, x.trade, supplierName(m, x), bankName(m, x)].join(' ').toLowerCase().includes(needle));
  const target = all.find((x) => x.id === to);
  const move = () => {
    setTried(true);
    if (!target) return;
    fit.send({ type: 'moveQuote', line: l.id, to: target.id }, (p) => { notify(p.message ?? `The quote of ${l.name} now belongs to ${target.name}.`); close(); });
  };
  return (
    <Drawer open={open} onOpenChange={(o) => { if (!o) close(); }} title="Move the approved quote" description={`${l.name}, ${bankName(m, l)}, ${qtyText(l.qty)}, ${lineValue(l)}`}
      footer={<><FooterError>{tried && !target ? 'Choose an LC line.' : null}</FooterError><Button onClick={close}>Cancel</Button><Button variant="primary" busy={fit.busy} disabled={!all.length} onClick={move}>Move quote</Button></>}>
      <div className="space-y-4">
        <Callout tone="info">{`${l.name} then has no quote. LC documents that were made for either line must be made again.`}</Callout>
        {plan.isPending ? <p className="text-base text-ink-600">Loading the LC plan.</p> : !all.length ? <Empty icon="calendar" title="No LC line can take this quote">A line must belong to a trade, must not have its own approved quote, and must not be with the bank yet.</Empty> : (
          <fieldset>
            <legend className="text-md font-semibold">Choose the LC line that gets the quote</legend>
            {all.length > 6 && <div className="mt-3"><SearchBox value={find} onChange={setFind} label="Supplier, bank or trade" /></div>}
            <div className="mt-3 divide-y divide-line rounded-md border border-line">{rows.map((x) => (
              <label key={x.id} className="flex cursor-pointer items-start gap-3 px-4 py-3 hover:bg-surface-2">
                <input type="radio" name="move-to" checked={to === x.id} onChange={() => setTo(x.id)} className="mt-1 size-4 shrink-0 accent-brand-600" />
                <span className="min-w-0 flex-1"><span className="block font-medium">{bankName(m, x)}, {qtyText(x.qty)}, {lineValue(x)}</span>
                  <span className="block text-sm text-ink-600">{x.name}, {x.trade === t.id ? 'this trade' : `trade ${x.tradeName ?? x.trade}`}, {supplierName(m, x)}, {payText(x.payment)}, {x.date ? `LC date ${when(x.date)}` : 'no LC date'}</span>
                  {x.quote && <span className="block text-sm text-warn">This line has a quote without the go-ahead. The moved quote takes its place.</span>}</span>
                {x.trade === t.id && <Badge tone="ok">Same trade</Badge>}
              </label>))}
              {!rows.length && <p className="px-4 py-3 text-base text-ink-600">No LC line matches the search.</p>}
            </div>
          </fieldset>)}
      </div>
      {fit.dialog}
    </Drawer>
  );
}
