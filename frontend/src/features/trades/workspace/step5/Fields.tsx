// Purpose: the MT 700 fields of one LC draft. Each value shows its source; a required field with no
// value shows "To fill"; an edit of a contract value shows "Differs from contract" with the contract
// value. A field the master data or the bank words also shows what the contract says on it, and a SWIFT
// code typed by hand carries the server's note to check it. Locked fields (quantity, price, amount, issuing bank, funding code) have
// no edit button (Q-S5-A08-1). The expiry date is a date the user enters, with the contract's
// expiry rule shown beside it (Q-S5-F12-1). Every save is one command, logged with old and new value.
import { useState } from 'react';
import { dmyToIso, fieldName, toFill } from '@/api/rules/lc';
import type { Pack, SwiftField } from '@/api/types';
import { Button, IconButton } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Badge, Empty, Mono } from '@/components/ui/display';
import { DateInput, Switch, Textarea } from '@/components/ui/form';
import { Tip } from '@/components/ui/overlay';
import { useWork } from '../context';
import { SourceChip, useExpiryRule } from './lib';

const LOCK_NOTE: Record<string, string> = {
  price: 'From the confirmed contract. To change it, reopen step 2.',
};
const lockNote = (f: SwiftField) => LOCK_NOTE[f.key] ?? 'From the LC line of the plan and its funding quote. To change it, open step 4.';

function FieldRow({ f, pack, editable }: { f: SwiftField; pack: Pack; editable: boolean }) {
  const { act, busy } = useWork();
  const rule = useExpiryRule();
  const [edit, setEdit] = useState<string | null>(null);
  const isDate = f.key === 'expiry' || f.key === 'expiryDate';
  const empty = toFill(f);
  const differs = !!f.contractValue && f.contractValue !== f.value;
  const save = async () => {
    if (edit == null) return;
    const ok = isDate
      ? await act({ type: 'setDeclaration', line: pack.line, key: 'expiry', value: edit || null }, `${fieldName(f)} saved`)
      : await act({ type: 'editSwift', line: pack.line, key: f.key, value: edit }, `${fieldName(f)} saved`, { description: 'The documents of this draft use the new value.' });
    if (ok) setEdit(null);
  };
  const restore = () => act({ type: 'editSwift', line: pack.line, key: f.key, value: '' }, `${fieldName(f)} restored`, { description: 'The value from its source is used again.' });

  return (
    <li className="grid gap-x-4 gap-y-2 border-b border-line px-5 py-3 last:border-b-0 md:grid-cols-[14rem_minmax(0,1fr)_auto]">
      <div className="flex gap-2 text-sm text-ink-600">
        <Mono className="inline-block w-8 shrink-0 text-xs leading-5 text-ink-500">{f.tag}</Mono>
        <span className="min-w-0">{f.label}{f.required || f.locked ? '' : ' (optional)'}</span>
      </div>
      <div className="min-w-0">
        {edit != null ? (
          <div className="space-y-2">
            {isDate
              ? <DateInput aria-label={`New value for ${f.label}`} value={edit} onChange={setEdit} className="max-w-48" />
              : <Textarea autoFocus rows={Math.min(8, Math.max(2, edit.split('\n').length + 1))} aria-label={`New value for ${f.label}`} value={edit} onChange={(e) => setEdit(e.target.value)} />}
            <div className="flex gap-2"><Button size="sm" variant="primary" busy={busy} onClick={save}>Save</Button><Button size="sm" variant="ghost" onClick={() => setEdit(null)}>Cancel</Button></div>
          </div>
        ) : (
          <div className="flex flex-wrap items-start gap-2">
            {empty ? <Badge tone="bad" icon="alert">To fill</Badge> : f.value ? <span className="min-w-0 whitespace-pre-line break-words text-base">{f.value}</span> : <span className="text-base text-ink-500">Not stated</span>}
            {f.edited && !differs && <Badge icon="edit">Edited</Badge>}
            {differs && <Badge tone="warn">Differs from contract</Badge>}
          </div>
        )}
        {differs && edit == null && <p className="mt-1 text-sm text-ink-600">Contract: <span className="whitespace-pre-line">{f.contractValue}</span></p>}
        {f.hint && edit == null && <p className="mt-1 text-sm text-ink-500">{f.hint}</p>}
        {isDate && !f.hint && <p className="mt-1 text-sm text-ink-600">Contract expiry rule: {rule ?? 'The contract states no expiry rule.'}</p>}
        {f.contractText && edit == null && <p className="mt-1 text-sm text-ink-600">The contract says: <span className="whitespace-pre-line">{f.contractText}</span></p>}
        {f.flag && edit == null && <p className="mt-1 text-sm text-warn">{f.flag}</p>}
      </div>
      <div className="flex flex-wrap items-start gap-2 md:justify-end">
        <SourceChip source={f.source} />
        {f.locked ? (
          <Tip content={lockNote(f)}><span tabIndex={0} className="inline-flex h-6 items-center"><Badge icon="lock">Locked</Badge></span></Tip>
        ) : editable && edit == null && (
          <>
            <IconButton size="sm" icon="edit" label={`Change ${f.label}`} onClick={() => setEdit(isDate ? pack.declarations.expiry ?? dmyToIso(f.value) : f.value)} />
            {f.edited && !isDate && <IconButton size="sm" icon="undo" label={`Restore ${f.label}`} onClick={restore} />}
          </>
        )}
      </div>
    </li>
  );
}

export function FieldsTab({ pack, fields, editable }: { pack: Pack; fields: SwiftField[]; editable: boolean }) {
  const [only, setOnly] = useState(false);
  const open = fields.filter(toFill);
  const list = only ? open : fields;
  return (
    <Card>
      <div className="flex flex-wrap items-center gap-3 border-b border-line px-5 py-3">
        <Switch checked={only} onChange={setOnly} label={`Show only fields to fill (${open.length})`} />
        {editable && <span className="ml-auto text-sm text-ink-500">Edits change only this draft and are saved in the trade log.</span>}
      </div>
      {list.length === 0
        ? <Empty icon="check" title="Nothing left to fill">Every required field of this draft has a value.</Empty>
        : <ul>{list.map((f) => <FieldRow key={f.key} f={f} pack={pack} editable={editable} />)}</ul>}
    </Card>
  );
}
