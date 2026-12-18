// Purpose: links the seller of a trade to the Supplier Master when no record has exactly the same
// name (S6-M02, Q-S6-M02-1). The name as the document writes it stays on the trade. The LC clauses
// of step 5 and the supplier figures of MIS come from the record chosen here.
import { useState } from 'react';
import { useAccess } from '@/api';
import { Button } from '@/components/ui/Button';
import { Callout } from '@/components/ui/display';
import { useWork } from './context';
import { MasterSelect } from './shared';

export function SupplierLink() {
  const { t, m, act, busy } = useWork();
  const { canEdit } = useAccess('trade');
  const [chosenId, setPick] = useState('');
  const seller = t.supplier?.trim();
  if (!seller || m.suppliers.some((s) => s.id === t.supplier)) return null;
  const options = m.suppliers.filter((s) => s.status !== 'Draft').map((s) => ({ value: s.id, label: s.name }));
  // The record can be added to the master after the document arrived: it is proposed, and a user links it.
  const same = m.suppliers.find((s) => s.status !== 'Draft' && s.name.trim().toLowerCase() === seller.toLowerCase());
  const pick = chosenId || same?.id || '';
  const chosen = m.suppliers.find((s) => s.id === pick);
  return (
    <div className="mb-6">
      <Callout tone="warn" title={same ? 'The seller is not linked to the Supplier Master yet' : 'The seller is not in the Supplier Master'}>
        <p>The document names {seller}. {same ? 'The master now has a supplier with this name. Link it' : 'No supplier in the master has exactly this name. Choose the supplier it is'}, so that the LC drafts take the right clauses and the reports count this trade under it.</p>
        {!canEdit ? <p className="mt-1">The Trade team makes this link.</p>
          : options.length === 0 ? <p className="mt-1">The Supplier Master is empty. Ask an administrator to add the supplier first.</p> : (
            <div className="mt-3 flex flex-wrap items-center gap-2">
              <div className="w-full sm:w-80"><MasterSelect label="Supplier in the master" value={pick} onChange={setPick} options={options} /></div>
              <Button variant="primary" icon="link" disabled={!pick} busy={busy} onClick={() => void act({ type: 'linkSupplier', supplier: pick }, `Seller linked to ${chosen?.name}`)}>Link the supplier</Button>
            </div>
          )}
      </Callout>
    </div>
  );
}
