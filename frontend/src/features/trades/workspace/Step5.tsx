// Purpose: Step 5, the LC applications. Each LC line of the trade that needs an LC has its own application, in its
// own tab. The application exists as soon as the line is linked (D33) and fills itself from the contract, the plan,
// the funding quote and the masters. The bank's documents are made when steps 2 and 3 are approved, the quantity
// fits the contract and finance gave the go-ahead. The signed papers go to the bank by hand; the user records the
// day, which locks the line (D36), and later the LC number.
import { useState } from 'react';
import { useNavigate } from 'react-router';
import { useAccess } from '@/api';
import { byRef } from '@/api/domain';
import type { Pack, PlanLine } from '@/api/types';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Callout, Empty } from '@/components/ui/display';
import { TabPanel, Tabs } from '@/components/ui/Tabs';
import { andList, bankName, lineValue, needsLc, qtyText } from '@/features/plan/shared';
import { cn } from '@/lib/cn';
import { plural } from '@/lib/format';
import { useWork } from './context';
import { packStatus } from './step5/lib';
import { PackBar, PackPanel } from './step5/PackPanel';

const DOT: Record<Pack['state'], string> = { draft: 'bg-line-strong', documents: 'bg-brand-300', submitted: 'bg-brand-500', approved: 'bg-brand-500', given: 'bg-brand-700', issued: 'bg-ok' };

interface Item { key: string; line?: PlanLine; pack?: Pack }

export default function Step5() {
  const { t, m, roleNote } = useWork();
  const nav = useNavigate();
  const { canView } = useAccess('lc');
  const need = t.lines.filter(needsLc);
  // An LC made before the LC plan came into use has no line; it stays visible.
  const old = t.packs.filter((p) => (p.state === 'given' || p.state === 'issued') && !need.some((l) => l.id === p.line));
  const items: Item[] = [...need.map((l) => ({ key: l.id, line: l, pack: t.packs.find((p) => p.line === l.id) })), ...old.map((p) => ({ key: `pack-${p.id}`, pack: p }))];
  const [sel, setSel] = useState(items.find((i) => i.pack?.state !== 'issued')?.key ?? '');
  if (!canView) return <Card><Empty icon="lock" title="You do not have access to the LC applications">Ask an administrator if you need them for your work.</Empty></Card>;
  const toFinancing = <Button variant="primary" onClick={() => nav(`/trades/${t.id}/4`, { preventScrollReset: true })}>Open financing</Button>;
  if (!items.length) {
    return (
      <Card>{t.lines.length
        ? <Empty icon="file-check" title="This trade needs no LC">The payment of every line is CAD, so no LC application is prepared.</Empty>
        : <Empty icon="file" title="No LC to prepare yet" action={toFinancing}>Link the LC lines of this trade in step 4. Each line then gets its own LC application here.</Empty>}
      </Card>);
  }
  const current = items.find((i) => i.key === sel) ?? items[0]!;
  const next = items.find((i) => i.key !== current.key && i.pack?.state !== 'issued');
  const name = (i: Item) => (i.line ? bankName(m, i.line, true) : byRef(m.banks, i.pack?.bank)?.short ?? 'Earlier LC');
  const issued = items.filter((i) => i.pack?.state === 'issued').length;
  return (
    <div className="space-y-6">
      {roleNote && <Callout tone="neutral" icon="lock">{roleNote}</Callout>}
      {items.length > 1 && <p className="text-base text-ink-600">This trade has {plural(items.length, 'LC')}. Each one has its own application, with the documents of its own bank. {issued ? `${issued} of ${items.length} issued.` : ''}</p>}
      <Tabs label="LC applications" value={current.key} onChange={setSel} tabs={items.map((i) => ({
        value: i.key,
        label: (
          <span className="flex items-center gap-2"><span className={cn('size-2 rounded-full', i.pack ? DOT[i.pack.state] ?? 'bg-line-strong' : 'bg-line-strong')} aria-hidden="true" />{name(i)}
            <span className="text-ink-500 max-sm:sr-only">{[i.line?.name, i.line && qtyText(i.line.qty), i.pack && packStatus(i.pack)].filter(Boolean).join(', ')}</span></span>),
      }))}>
        {items.map((i) => (
          <TabPanel key={i.key} value={i.key}>
            {i.pack ? <PackPanel pack={i.pack} line={i.line} /> : i.line && (
              <Card><Empty icon="bank" title={`The LC application of ${i.line.name} is not made yet`} action={toFinancing}>
                {i.line.waitingFor.length ? `It opens when these details are known: ${andList(i.line.waitingFor)}.` : 'It opens when the LC bank of the line is in the bank master.'} {qtyText(i.line.qty)}, {lineValue(i.line)}.
              </Empty></Card>)}
          </TabPanel>))}
      </Tabs>
      {current.pack && <PackBar key={current.key} pack={current.pack} line={current.line} next={next ? { label: name(next), go: () => setSel(next.key) } : undefined} />}
    </div>
  );
}
