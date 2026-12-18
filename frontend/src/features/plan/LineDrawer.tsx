// Purpose: one LC line of the plan in a drawer: move it to another trade, change its bank, quantity, rate, currency,
// LC date or payment, and read who changed what. A line is locked once its LC application is with the bank.
// The funding quote goes with the line to another trade. When it was approved for other values, the user sees what
// differs and decides (useFit). Before saving, the drawer says what the change clears.
// Scope: decisions D31 to D34, D42; only finance and treasury change an LC date (D32).
import { useState } from 'react';
import { useAccess, useMasters, usePlanLine, useTrades, type LineChanges } from '@/api';
import { byRef } from '@/api/domain';
import type { Masters, PaymentKind, PlanLineDetail, Trade } from '@/api/types';
import { Button } from '@/components/ui/Button';
import { Fact } from '@/components/ui/Card';
import { Callout, ErrorState, Skeleton } from '@/components/ui/display';
import { DateInput, Field, Input, Select, type Option } from '@/components/ui/form';
import { Drawer } from '@/components/ui/overlay';
import { notify } from '@/components/ui/toast';
import { tradeText } from '@/features/trades/TradeRef';
import { fmt, money, when } from '@/lib/format';
import { bankName, commodityName, LineStateText, lineValue, payText, qtyText, supplierName } from './shared';
import { useFit } from './useFit';

const num = (s: string) => { const n = Number(s.replace(/,/g, '').trim()); return s.trim() && Number.isFinite(n) && n > 0 ? n : null; };
/** "T-12, TC 4471, Supplier A, CPO 6,000 MT". */
const tradeLabel = (t: Trade, m: Masters) => [tradeText(t), byRef(m.suppliers, t.supplier)?.short, [byRef(m.commodities, t.commodity)?.code, t.qty ? `${fmt(t.qty)} MT` : ''].filter(Boolean).join(' ')].filter(Boolean).join(', ');
const DAYS = [180, 120, 90];
/** The currencies the trade documents use. */
const CURRENCIES = ['USD', 'EUR', 'INR', 'SGD', 'GBP', 'AED'];
const payKey = (kind: PaymentKind, days: number | null) => (kind === 'usance' ? `usance:${days ?? ''}` : kind);

export function LineDrawer({ id, onClose }: { id: string; onClose: () => void }) {
  const [open, setOpen] = useState(true);
  const q = usePlanLine(id); const masters = useMasters(); const trades = useTrades();
  const { canEdit } = useAccess('lc_plan');
  const close = () => { setOpen(false); setTimeout(onClose, 300); };
  const l = q.data, m = masters.data;
  const error = q.error ?? masters.error;
  const change = (o: boolean) => { if (!o) close(); };
  if (!l || !m || !trades.data) {
    return (
      <Drawer open={open} onOpenChange={change} title="LC line">
        {error ? <ErrorState error={error} onRetry={() => { void q.refetch(); void masters.refetch(); }} /> : <div className="space-y-3" aria-busy="true"><Skeleton className="h-9" /><Skeleton className="h-9" /><Skeleton className="h-40" /></div>}
      </Drawer>
    );
  }
  return canEdit && !l.locked
    ? <EditLine key={l.id} l={l} m={m} trades={trades.data} open={open} onOpenChange={change} close={close} />
    : (
      <Drawer open={open} onOpenChange={change} title={`${l.name}, ${bankName(m, l)}`} description={<LineStateText line={l} />} footer={<Button onClick={close}>Close</Button>}>
        {l.locked && <div className="mb-4"><Callout tone="info" icon="lock">{l.givenOn ? `The LC application was given to the bank on ${when(l.givenOn)}. This line cannot be changed.` : 'This line cannot be changed any more.'}</Callout></div>}
        <div className="grid grid-cols-2 gap-x-6 gap-y-4">
          <Fact label="Trade">{l.trade ? l.tradeName ?? l.trade : 'Not linked yet'}</Fact><Fact label="Supplier">{supplierName(m, l)}</Fact>
          <Fact label="LC bank">{bankName(m, l)}</Fact><Fact label="Vessel">{l.vessel ?? 'Not known yet'}</Fact>
          <Fact label="Quantity"><span className="num">{qtyText(l.qty)}</span></Fact><Fact label="Rate per MT"><span className="num">{l.rate == null ? 'Not known yet' : `${l.currency} ${fmt(l.rate)}`}</span></Fact>
          <Fact label="LC value"><span className="num">{lineValue(l)}</span></Fact><Fact label="Commodity">{commodityName(m, l) || 'Not known yet'}</Fact>
          <Fact label="LC date">{l.date ? when(l.date) : 'Not known yet'}</Fact><Fact label="Payment">{payText(l.payment)}</Fact>
          {l.lcNo && <Fact label="LC number">{l.lcNo}</Fact>}
        </div>
        <History l={l} />
      </Drawer>
    );
}

function EditLine({ l, m, trades, open, onOpenChange, close }: { l: PlanLineDetail; m: Masters; trades: Trade[]; open: boolean; onOpenChange: (o: boolean) => void; close: () => void }) {
  const fit = useFit();
  const canDate = useAccess('go_ahead').canEdit;
  const [trade, setTrade] = useState(l.trade ?? '');
  const [supplier, setSupplier] = useState(l.supplier ?? '');
  const [bank, setBank] = useState(l.bank ?? '');
  const [vessel, setVessel] = useState((l.vesselChoices.length > 1 ? l.nomination : l.vessel) ?? '');
  const [qty, setQty] = useState(l.qty == null ? '' : fmt(l.qty));
  const [rate, setRate] = useState(l.rate == null ? '' : fmt(l.rate));
  const [currency, setCurrency] = useState(l.currency || 'USD');
  const [date, setDate] = useState(l.date ?? '');
  const own = payKey(l.payment.kind, l.payment.days);
  const [pay, setPay] = useState(own);
  const [days, setDays] = useState('');
  const [tried, setTried] = useState(false);

  const q = num(qty), r = num(rate);
  const value = q && r ? q * r : null;
  const same = trade === (l.trade ?? '');
  const picked = trades.find((t) => t.id === trade);
  const pickVessel = same && l.vesselChoices.length > 1, typeVessel = !trade;
  const banks: Option[] = [...(l.bank ? [] : [{ value: '', label: l.bankText ? `${l.bankText} (not in the bank master)` : 'Choose the LC bank' }]),
    ...m.banks.filter((b) => b.role === 'Issuing' || b.id === l.bank).map((b) => ({ value: b.id, label: b.name }))];
  const pays: Option[] = [...(own ? [] : [{ value: '', label: l.payment.text || 'Choose the payment' }]),
    ...[...new Set([...DAYS, ...(l.payment.kind === 'usance' && l.payment.days ? [l.payment.days] : [])])].map((d) => ({ value: `usance:${d}`, label: `${d} days from BL` })),
    { value: 'usance:other', label: 'Another number of days from BL' }, { value: 'sight', label: 'LC at sight' }, { value: 'cad', label: 'CAD (no LC)' }];
  const otherDays = pay === 'usance:other' ? num(days) : null;
  const daysBad = pay === 'usance:other' && !(otherDays && Number.isInteger(otherDays) && otherDays <= 3650);
  // A value the plan never had may stay empty; a value that was there may not be emptied.
  const qtyBad = !q && (!!qty.trim() || l.qty != null), rateBad = !r && (!!rate.trim() || l.rate != null), dateBad = !date && !!l.date;

  // The same rules as on the server, so the user knows before saving what must be done again.
  const moved = !same || (!trade && !!supplier && supplier !== (l.supplier ?? ''));
  const terms = (!!bank && bank !== (l.bank ?? '')) || (!!q && q !== l.qty) || (!!r && r !== l.rate) || currency !== (l.currency || 'USD') || pay !== own;
  const newVessel = pickVessel && !!vessel && vessel !== l.nomination;
  const until = l.quote?.validUntil;
  const late = !!until && !!date && date !== l.date && date > until;
  const removed = [
    (terms || late) && l.quote?.goAhead && (terms ? 'Finance must give the go-ahead again.' : `The quote ends on ${when(until)}, before the new LC date, so finance must give the go-ahead again.`),
    moved && l.trade && 'The LC draft of this line is removed.',
    !moved && terms && l.trade && 'The LC documents and the values typed in the LC fields are cleared. The expiry date stays.',
    !moved && !terms && newVessel && 'The LC documents that were made are cleared.',
  ].filter((x) => typeof x === 'string');

  const save = () => {
    setTried(true);
    if (qtyBad || rateBad || dateBad || daysBad) return;
    const c: LineChanges = {};
    if (!same) c.trade = trade || null;
    if (!trade && supplier && supplier !== (l.supplier ?? '')) c.supplier = supplier;
    if (bank && bank !== (l.bank ?? '')) c.bank = bank;
    if (pickVessel ? vessel && vessel !== l.nomination : typeVessel && vessel.trim() && vessel.trim() !== (l.vessel ?? '')) c.vessel = vessel.trim();
    if (q && q !== l.qty) c.qty = q;
    if (r && r !== l.rate) c.rate = r;
    if (currency !== (l.currency || 'USD')) c.currency = currency;
    if (date && date !== (l.date ?? '')) c.date = date;
    if (pay !== own) { const [kind, d] = pay.split(':') as [PaymentKind, string?]; c.payment = { kind, days: kind === 'usance' ? otherDays ?? Number(d) : null }; }
    if (!Object.keys(c).length) { close(); return; }
    fit.send({ type: 'changeLine', line: l.id, changes: c }, (p) => { notify(p.message ?? `${l.name} is saved.`); close(); });
  };
  return (
    <Drawer open={open} onOpenChange={onOpenChange} title={`${l.name}, ${bankName(m, l)}`} description={<LineStateText line={l} />}
      footer={<><Button onClick={close}>Cancel</Button><Button variant="primary" icon="save" busy={fit.busy} onClick={save}>Save changes</Button></>}>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Trade" className="sm:col-span-2" hint="Choose another trade to move this LC there.">{(id, d) => (
          <Select id={id} aria-describedby={d} value={trade} onChange={setTrade}
            options={[{ value: '', label: 'Not linked yet' }, ...(l.trade && !trades.some((t) => t.id === l.trade) ? [{ value: l.trade, label: l.tradeName ?? l.trade }] : []), ...trades.map((t) => ({ value: t.id, label: tradeLabel(t, m) }))]} />)}
        </Field>
        <Field label="Supplier" className="sm:col-span-2" hint={trade ? 'The supplier is the one of the trade.' : undefined}>{(id, d) => (
          trade ? <Input id={id} aria-describedby={d} disabled value={same || !picked ? supplierName(m, l) : m.suppliers.find((s) => s.id === picked.supplier)?.name ?? 'Supplier of the trade'} />
            : <Select id={id} value={supplier} onChange={setSupplier} options={[...(l.supplier ? [] : [{ value: '', label: l.supplierText ? `${l.supplierText} (not in the supplier master)` : 'Choose the supplier' }]), ...m.suppliers.map((s) => ({ value: s.id, label: s.name }))]} />)}
        </Field>
        <Field label="LC bank" className="sm:col-span-2">{(id) => <Select id={id} value={bank} onChange={setBank} options={banks} />}</Field>
        <Field label="Vessel" className="sm:col-span-2" hint={typeVessel ? undefined : pickVessel ? 'This trade has more than one vessel.' : 'The vessel comes from the trade.'}>{(id, d) => (
          pickVessel ? <Select id={id} aria-describedby={d} value={vessel} onChange={setVessel} placeholder="Choose the vessel" options={l.vesselChoices.map((v) => ({ value: v.id, label: v.name }))} />
            : typeVessel ? <Input id={id} value={vessel} maxLength={120} placeholder="Not known yet" onChange={(e) => setVessel(e.target.value)} />
              : <Input id={id} aria-describedby={d} disabled value={same ? l.vessel ?? 'Not known yet' : 'The vessel of the trade is used'} />)}
        </Field>
        <Field label="Quantity (MT)" error={tried && qtyBad ? 'Enter a quantity above 0.' : undefined}>{(id, d) => <Input id={id} aria-describedby={d} inputMode="decimal" className="num" value={qty} invalid={tried && qtyBad} onChange={(e) => setQty(e.target.value)} />}</Field>
        <Field label="Rate per MT" error={tried && rateBad ? 'Enter a rate above 0.' : undefined}>{(id, d) => <Input id={id} aria-describedby={d} inputMode="decimal" className="num" value={rate} invalid={tried && rateBad} onChange={(e) => setRate(e.target.value)} />}</Field>
        <Field label="Currency">{(id) => <Select id={id} value={currency} onChange={setCurrency} options={[...new Set([currency, ...CURRENCIES])].sort((a, b) => Number(b === 'USD') - Number(a === 'USD')).map((x) => ({ value: x, label: x }))} />}</Field>
        <Field label="LC date" error={tried && dateBad ? 'Enter the LC date.' : undefined} hint={canDate ? 'The LC must not go to the bank before this date.' : 'Only finance can change the LC date.'}>{(id, d) => <DateInput id={id} aria-describedby={d} value={date} onChange={setDate} disabled={!canDate} invalid={tried && dateBad} />}</Field>
        <Field label="Payment">{(id) => <Select id={id} value={pay} onChange={setPay} options={pays} />}</Field>
        {pay === 'usance:other' && <Field label="Days from BL" error={tried && daysBad ? 'Enter a whole number of days, up to 3650.' : undefined}>{(id, d) => <Input id={id} aria-describedby={d} inputMode="numeric" className="num" value={days} invalid={tried && daysBad} onChange={(e) => setDays(e.target.value)} />}</Field>}
      </div>
      <div className="mt-5 flex flex-wrap justify-between gap-2 rounded-md bg-surface-2 px-4 py-3 text-base"><span className="text-ink-600">LC value</span>
        <span className="num font-semibold">{value == null ? 'Not known yet' : money(value, currency)}</span></div>
      {removed.length > 0 && <div className="mt-4"><Callout tone="warn" title="What this change clears">{removed.join(' ')}</Callout></div>}
      {moved && l.quote && <p className="mt-3 text-sm text-ink-600">The funding quote goes with the line.{l.quote.goAhead ? ' If it was approved for other values, you see what differs before anything is saved.' : ''}</p>}
      {fit.dialog}
      <History l={l} />
    </Drawer>
  );
}

function History({ l }: { l: PlanLineDetail }) {
  return (
    <section className="mt-6">
      <h3 className="text-md font-semibold">History</h3>
      {l.history.length ? (
        <ul className="mt-2 divide-y divide-line">{l.history.map((h, i) => <li key={i} className="py-2.5 text-base"><strong className="font-medium">{h.who}</strong>: {h.what}<div className="text-sm text-ink-500">{when(h.t)}</div></li>)}</ul>
      ) : <p className="mt-2 text-base text-ink-600">Nobody has changed this line yet.</p>}
    </section>
  );
}
