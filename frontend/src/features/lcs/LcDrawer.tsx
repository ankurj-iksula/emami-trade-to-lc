// Purpose: the detail of one LC in a drawer: status, LC number once recorded, amount, bank,
// supplier, vessel, when the pack was sent to the bank and a link to the trade it belongs to. Read-only. Funding code and confirmation
// cost show only to users who may view financing (Q-S6-A06-1). Also the status tones the register uses.
import { useState } from 'react';
import { Link } from 'react-router';
import { useTrade } from '@/api';
import { byRef } from '@/api/domain';
import type { Lc, LcStatus, Masters, Tone } from '@/api/types';
import { Button } from '@/components/ui/Button';
import { Fact } from '@/components/ui/Card';
import { Badge, Mono } from '@/components/ui/display';
import { Drawer } from '@/components/ui/overlay';
import { fmt, NR, show, usd, when } from '@/lib/format';

export const LC_STATUSES: LcStatus[] = ['Draft', 'Submitted for approval', 'Approved', 'Sent to bank', 'Issued'];
export const STATUS_TONE: Record<LcStatus, Tone> = { Draft: 'neutral', 'Submitted for approval': 'info', Approved: 'info', 'Sent to bank': 'info', Issued: 'ok' };

const SENT: LcStatus[] = ['Sent to bank', 'Issued'];

/** When the pack was emailed to the bank and by whom, read from the trade's LC draft. */
function SentFact({ lc }: { lc: Lc }) {
  const trade = useTrade(lc.trade);
  const p = trade.data?.packs.find((x) => x.id === lc.id);
  const text = trade.isPending ? 'Loading' : p?.sentAt ? `${when(p.sentAt)}${p.sentBy ? `, by ${p.sentBy}` : ''}` : NR;
  return <Fact label="Sent to bank">{text}</Fact>;
}

export function LcDrawer({ lc, masters, finView, tradeExists, onClose }: { lc: Lc; masters: Masters; finView: boolean; tradeExists: boolean; onClose: () => void }) {
  const [open, setOpen] = useState(true);
  /** Every way out uses this, so the same record can be opened again. */
  const close = () => { setOpen(false); setTimeout(onClose, 300); };
  const bank = byRef(masters.banks, lc.bank);
  const supplier = byRef(masters.suppliers, lc.supplier);
  const unit = lc.qty ? lc.amount / lc.qty : 0;
  return (
    <Drawer open={open} onOpenChange={(o) => { if (!o) close(); }}
      title={lc.no ? `LC ${lc.no}` : `LC draft for ${bank?.short ?? lc.bank}, trade ${lc.trade}`}
      description={<span className="inline-flex flex-wrap items-center gap-2"><Badge tone={STATUS_TONE[lc.status]}>{lc.status}</Badge>{!lc.no && <span>The LC number is recorded after the bank issues the LC.</span>}</span>}
      footer={<><Button onClick={close}>Close</Button>{tradeExists && <Link to={`/trades/${lc.trade}/5`} className="inline-flex h-9 items-center rounded-md bg-brand-600 px-3.5 text-base font-medium text-white hover:bg-brand-700">Open trade {lc.trade}, step 5</Link>}</>}>
      <div className="grid grid-cols-2 gap-x-6 gap-y-4">
        <Fact label="LC number">{lc.no ? <Mono>{lc.no}</Mono> : 'Not issued yet'}</Fact>
        <Fact label="Issue date">{lc.issued ? when(lc.issued) : 'Not issued yet'}</Fact>
        <Fact label="LC amount"><span className="num">{usd(lc.amount)}</span></Fact>
        <Fact label="Quantity"><span className="num">{fmt(lc.qty)} MT</span></Fact>
        <Fact label="Price per MT"><span className="num">{unit ? usd(unit) : NR}</span></Fact>
        <Fact label="Commodity">{lc.commodity || NR}</Fact>
        <Fact label="Tenor">{show(lc.tenorDays, (x) => `${x} days`)}</Fact>
        <Fact label="Vessel">{show(lc.vessel)}</Fact>
        {finView && <Fact label="Funding code">{show(lc.fundingCode)}</Fact>}
        {finView && <Fact label="Confirmation cost">{show(lc.confPct, (x) => `${x.toFixed(2)}% per year`)}</Fact>}
        {SENT.includes(lc.status) ? (tradeExists ? <SentFact lc={lc} /> : <Fact label="Sent to bank">{NR}</Fact>) : <Fact label="Sent to bank">Not sent yet</Fact>}
        <Fact label="Trade">{lc.trade}</Fact>
      </div>
      <h3 className="mb-2 mt-6 text-md font-semibold">Issuing bank</h3>
      <dl className="grid grid-cols-[8rem_1fr] gap-y-1.5 text-base">
        <dt className="text-ink-500">Bank</dt><dd>{bank?.name ?? lc.bank}</dd>
        {bank && <><dt className="text-ink-500">SWIFT</dt><dd>{bank.swift ? <Mono>{bank.swift}</Mono> : NR}</dd><dt className="text-ink-500">Branch</dt><dd>{show(bank.branch)}</dd></>}
      </dl>
      <h3 className="mb-2 mt-6 text-md font-semibold">Beneficiary</h3>
      <dl className="grid grid-cols-[8rem_1fr] gap-y-1.5 text-base">
        <dt className="text-ink-500">Supplier</dt><dd>{supplier?.name ?? lc.supplier}</dd>
        {supplier?.country && <><dt className="text-ink-500">Country</dt><dd>{supplier.country}</dd></>}
      </dl>
      <p className="mt-6 text-sm text-ink-500">Amendments, shipping documents and payment of the LC are handled outside the system.</p>
    </Drawer>
  );
}
