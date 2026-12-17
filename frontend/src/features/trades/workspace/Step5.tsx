// Purpose: Step 5, LC preparation. Shows the allocation approved in step 4 and makes one LC draft
// per allocated bank with "Create LC drafts" (S5-A02, S5-A03). Creation is blocked with a named
// reason when the supplier has no standard clauses (Q-S5-F22-1), and skipped per bank when the bank
// has no document templates (Q-S5-A04-1). Drafts put on hold by a reopened allocation are remade
// after the allocation is approved again; the old drafts are kept as cancelled (Q-S5-A03-1).
// Each draft opens in its own tab (PackPanel).
import { useState } from 'react';
import { isLive, PACK_STATUS } from '@/api/rules/lc';
import type { Pack } from '@/api/types';
import { ActionBar } from '@/components/layout/AppShell';
import { Button } from '@/components/ui/Button';
import { Card, CardBody, CardHeader } from '@/components/ui/Card';
import { Badge, Callout, Empty, StateText } from '@/components/ui/display';
import { TabPanel, Tabs } from '@/components/ui/Tabs';
import { Table, TBody, Td, Th, THead, Tr } from '@/components/ui/table';
import { cn } from '@/lib/cn';
import { fmt, plural, show, usd, when } from '@/lib/format';
import { useLookups, useWork } from './context';
import { STATE_TONE } from './step5/lib';
import { PackPanel } from './step5/PackPanel';

const DOT: Record<Pack['state'], string> = {
  draft: 'bg-line-strong', submitted: 'bg-brand-500', approved: 'bg-ok', sent: 'bg-brand-500', issued: 'bg-ok', onHold: 'bg-[#c27a00]', cancelled: 'bg-ink-400',
};

/** The approved allocation and the action that makes the drafts still missing. */
function Allocation() {
  const { t, m, act, busy, readOnly, roleNote } = useWork();
  const { supplier } = useLookups();
  const fin = t.financing!;
  const live = t.packs.filter(isLive);
  const banks = fin.banks.filter((b) => (fin.alloc[b] ?? 0) > 0);
  const bankOf = (id: string) => m.banks.find((b) => b.id === id);
  const need = banks.filter((b) => !live.some((p) => p.bank === b));
  const noTpl = need.filter((b) => !bankOf(b)?.templates.length);
  const canMake = need.filter((b) => !noTpl.includes(b));
  const noClauses = !supplier?.clauses.some((c) => c.trim());
  const contractOk = t.contractStatus === 'confirmed';
  const held = live.some((p) => p.state === 'onHold');
  const total = banks.reduce((s, b) => s + (fin.alloc[b] ?? 0), 0);
  const blocked = noClauses || !contractOk;

  return (
    <Card>
      <CardHeader level={3} title="Approved bank allocation"
        meta={fin.approvedBy ? `Approved by ${fin.approvedBy} on ${when(fin.approvedAt)}` : 'Approved in step 4'} />
      <Table label="Approved bank allocation">
        <THead><Th>Bank</Th><Th num>Quantity</Th><Th>Funding code</Th><Th>Confirmation cost</Th><Th>Document templates</Th><Th>LC draft</Th></THead>
        <TBody>
          {banks.map((id) => {
            const b = bankOf(id); const q = fin.quotes[id]; const p = live.find((x) => x.bank === id);
            return (
              <Tr key={id}>
                <Td label="Bank" strong>{b?.name ?? id}</Td>
                <Td label="Quantity" num>{fmt(fin.alloc[id] ?? 0)} MT</Td>
                <Td label="Funding code">{show(q?.fundingCode)}</Td>
                <Td label="Confirmation cost">{show(q?.confPct, (x) => `${x.toFixed(2)}% per year`)}</Td>
                <Td label="Templates">{b?.templates.length ? <StateText tone="ok">{plural(b.templates.length, 'template')}</StateText> : <StateText tone="bad">None in the Bank Master</StateText>}</Td>
                <Td label="LC draft">{p ? <Badge tone={STATE_TONE[p.state]}>{PACK_STATUS[p.state]}</Badge> : <span className="text-ink-500">Not made yet</span>}</Td>
              </Tr>
            );
          })}
        </TBody>
      </Table>
      <CardBody className="space-y-3 border-t border-line">
        <p className="num text-sm text-ink-600">{plural(banks.length, 'bank')}, {fmt(total)} MT in total. One LC draft is made for each bank, with that bank's own document set.</p>
        {!contractOk && <Callout tone="bad" title="The contract is not confirmed">LC drafts can be made only from a confirmed contract. Approve the contract in step 2 first.</Callout>}
        {noClauses && need.length > 0 && <Callout tone="bad" title={`${supplier?.name ?? 'The supplier'} has no standard clauses`}>LC drafts cannot be made until the admin adds this supplier's standard clauses in the Supplier Master (Admin, Suppliers).</Callout>}
        {noTpl.length > 0 && need.length > 0 && (
          <Callout tone="warn" title={`No LC draft can be made for ${noTpl.map((b) => bankOf(b)?.short ?? b).join(', ')}`}>
            The Bank Master has no document templates for {noTpl.length === 1 ? 'this bank' : 'these banks'}, and another bank's templates are never used.
            {canMake.length > 0 ? ' Drafts for the other banks are still made.' : ''} Ask the admin to load the templates (Admin, Banks), then create the missing draft here.
          </Callout>
        )}
        {need.length > 0 && !held && (roleNote ? null : !readOnly && (
          <div className="flex flex-wrap items-center gap-3">
            <Button variant="primary" icon="plus" busy={busy} disabled={blocked || !canMake.length}
              onClick={() => act({ type: 'createLc' }, canMake.length === 1 ? 'Created 1 LC draft' : `Created ${canMake.length} LC drafts`, { description: canMake.map((b) => bankOf(b)?.short ?? b).join(', ') })}>
              {live.length ? `Create the missing LC ${canMake.length === 1 ? 'draft' : 'drafts'}` : 'Create LC drafts'}
            </Button>
            <span className="text-sm text-ink-600">{canMake.length ? `Makes ${plural(canMake.length, 'draft')}: ${canMake.map((b) => bankOf(b)?.short ?? b).join(', ')}.` : 'No draft can be made yet.'}</span>
          </div>
        ))}
      </CardBody>
    </Card>
  );
}

function OnHold({ held }: { held: Pack[] }) {
  const { t, act, confirm, readOnly, roleNote } = useWork();
  const approved = t.financing?.status === 'approved';
  return (
    <Callout tone="warn" title={`${plural(held.length, 'LC draft')} on hold`}
      action={approved && !readOnly && !roleNote ? (
        <Button variant="primary" icon="refresh" onClick={() => confirm({ title: 'Remake the LC drafts?', body: 'The drafts on hold are kept as cancelled. New drafts are made from the allocation approved now. Edits and declarations are not copied.', confirm: 'Remake LC drafts', reasonLabel: 'Why are the drafts remade?', icon: 'refresh' },
          (reason) => act({ type: 'remakeLc', reason }, 'LC drafts remade', { description: 'The old drafts are kept as cancelled.' }))}>Remake LC drafts</Button>
      ) : undefined}>
      {held[0]?.holdReason ?? 'The allocation was reopened.'} {approved ? 'The allocation is approved again, so the drafts can be remade.' : 'The drafts can be remade after Treasury approves the allocation again.'}
    </Callout>
  );
}

function Cancelled({ packs }: { packs: Pack[] }) {
  const { bank } = useLookups();
  return (
    <details className="rounded-lg border border-line bg-surface">
      <summary className="cursor-pointer px-5 py-3 text-base font-medium">Cancelled drafts ({packs.length}), kept for the record</summary>
      <ul className="border-t border-line">{packs.map((p) => (
        <li key={p.id} className="flex flex-wrap items-center gap-3 border-b border-line px-5 py-2.5 text-sm last:border-b-0">
          <span className="font-medium">{bank(p.bank)?.short ?? p.bank}</span><span className="num">{fmt(p.qty)} MT, {usd(p.amount)}</span>
          <span className="text-ink-600">{p.holdReason ?? 'Cancelled'}</span>
        </li>))}
      </ul>
    </details>
  );
}

export default function Step5() {
  const { t } = useWork();
  const { bank } = useLookups();
  const live = t.packs.filter(isLive);
  const held = live.filter((p) => p.state === 'onHold');
  const cancelled = t.packs.filter((p) => p.state === 'cancelled');
  const [sel, setSel] = useState(live.find((p) => p.state !== 'issued')?.bank ?? live[0]?.bank ?? '');
  const fin = t.financing;
  if (!fin || fin.status !== 'approved') {
    return <Empty icon="bank" title="LC drafts are made after Treasury approves the allocation">When the bank allocation in step 4 is approved, one LC draft can be made here for each allocated bank.</Empty>;
  }
  const current = live.some((p) => p.bank === sel) ? sel : live[0]?.bank ?? '';
  const issued = live.filter((p) => p.state === 'issued').length;
  const waiting = live.filter((p) => p.state === 'submitted').length;
  return (
    <div className="space-y-5">
      <Allocation />
      {held.length > 0 && <OnHold held={held} />}
      {live.length === 0 ? (
        <Card><Empty icon="file" title="No LC drafts yet">Press "Create LC drafts" to make one draft for each bank in the approved allocation. Each draft is filled from the confirmed contract, the allocation, the masters and the bank's templates.</Empty></Card>
      ) : (
        <Tabs label="LC drafts by bank" value={current} onChange={setSel} tabs={live.map((p) => ({
          value: p.bank,
          label: <span className="flex items-center gap-2">{bank(p.bank)?.short ?? p.bank}<span className={cn('size-2 rounded-full', DOT[p.state])} aria-hidden="true" /><span className="sr-only">{PACK_STATUS[p.state]}</span></span>,
        }))}>
          {live.map((p) => <TabPanel key={p.id} value={p.bank}><PackPanel pack={p} /></TabPanel>)}
        </Tabs>
      )}
      {cancelled.length > 0 && <Cancelled packs={cancelled} />}
      {live.length > 0 && t.status[5] !== 'done' && (
        <ActionBar tone={issued === live.length ? 'ok' : undefined}
          status={`${issued} of ${plural(live.length, 'LC')} issued.${waiting ? ` ${plural(waiting, 'draft')} waiting for approval.` : ''}`}>
          {live.filter((p) => p.bank !== current && p.state !== 'issued').slice(0, 1).map((p) => (
            <Button key={p.id} iconRight="arrow-right" onClick={() => setSel(p.bank)}>Go to {bank(p.bank)?.short ?? p.bank}, {PACK_STATUS[p.state].toLowerCase()}</Button>
          ))}
        </ActionBar>
      )}
    </div>
  );
}
