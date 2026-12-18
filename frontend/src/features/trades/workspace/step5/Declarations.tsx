// Purpose: the declarations the user completes on each LC draft; the system never fills them:
// FEMA declaration with the values the bank's form asks for (Q-S5-F17-1), OGL status from the admin list or typed while the list is empty
// (Q-S5-F18-1), insurance value with the tranche LC amount beside it (Q-S5-F19-1) and the marine
// insurance policy copy, uploaded to the pack (Q-S5-D08-1). Each one blocks submit while missing.
import { useState, type ReactNode } from 'react';
import { useLists, useUpload } from '@/api';
import type { Pack } from '@/api/types';
import { Button, IconButton } from '@/components/ui/Button';
import { Card, CardBody, CardHeader, Fact } from '@/components/ui/Card';
import { Badge, StateText } from '@/components/ui/display';
import { FileButton, OpenFile } from '@/components/ui/files';
import { Checkbox, Field, Input, Select } from '@/components/ui/form';
import { notifyError } from '@/components/ui/toast';
import { usd } from '@/lib/format';
import { useWork } from '../context';
import { femaGaps, femaName } from './lib';

const Done = ({ ok }: { ok: boolean }) => <StateText tone={ok ? 'ok' : 'bad'}>{ok ? 'Done' : 'Missing'}</StateText>;

function Row({ title, ok, children }: { title: string; ok: boolean; children: ReactNode }) {
  return (
    <div className="grid gap-x-6 gap-y-2 border-b border-line px-5 py-4 last:border-b-0 md:grid-cols-[14rem_minmax(0,1fr)]">
      <div><div className="text-base font-medium">{title}</div><Done ok={ok} /></div>
      <div className="min-w-0">{children}</div>
    </div>
  );
}

function Ogl({ pack, editable }: { pack: Pack; editable: boolean }) {
  const { act, busy } = useWork();
  const lists = useLists();
  const [text, setText] = useState(pack.declarations.ogl ?? '');
  const options = lists.data?.oglStatuses ?? [];
  const cur = pack.declarations.ogl;
  if (!editable) return <p className="text-base">{cur ?? 'Not set'}</p>;
  if (lists.isPending) return <p className="text-sm text-ink-500">Loading the OGL statuses.</p>;
  const set = (v: string | null) => act({ type: 'setDeclaration', line: pack.line, key: 'ogl', value: v }, 'OGL status saved');
  if (options.length) {
    const opts = [...options, ...(cur && !options.includes(cur) ? [cur] : [])].map((o) => ({ value: o, label: o }));
    return (
      <Field label="OGL status" hint="Pick the status for this import. The admin keeps this list.">
        {(id) => <div className="max-w-sm"><Select id={id} label="OGL status" placeholder="Choose the OGL status" value={cur ?? ''} onChange={(v) => set(v || null)} options={opts} /></div>}
      </Field>
    );
  }
  return (
    <Field label="OGL status" hint="The admin has not set up a list of OGL statuses yet, so type the status.">
      {(id, d) => (
        <div className="flex max-w-xl flex-wrap gap-2">
          <Input id={id} aria-describedby={d} value={text} onChange={(e) => setText(e.target.value)} className="min-w-0 flex-1" />
          <Button busy={busy} disabled={text.trim() === (cur ?? '')} onClick={() => set(text.trim() || null)}>Save</Button>
        </div>
      )}
    </Field>
  );
}

/** The values the bank's FEMA form asks for by name, for example a purpose code. The names come from
 *  the template when the documents are generated. An empty one stops the submit. */
function FemaValues({ pack, editable }: { pack: Pack; editable: boolean }) {
  const { act, busy } = useWork();
  const saved = pack.declarations.femaValues;
  const names = Object.keys(saved);
  const [text, setText] = useState(saved);
  if (!names.length) return pack.generatedAt ? null : <p className="mb-3 text-sm text-ink-500">When the FEMA form asks for more values, they appear here after the documents are made.</p>;
  if (!editable) return <div className="mb-3 grid gap-3 sm:grid-cols-2">{names.map((k) => <Fact key={k} label={femaName(k)} flag={!saved[k]}>{saved[k] || 'Not entered'}</Fact>)}</div>;
  const changed = Object.fromEntries(names.filter((k) => (text[k] ?? '').trim() !== saved[k]).map((k) => [k, (text[k] ?? '').trim()]));
  return (
    <div className="mb-4 space-y-3">
      <div className="grid gap-3 sm:grid-cols-2">
        {names.map((k) => (
          <Field key={k} label={femaName(k)}>
            {(id) => (
              <div className="flex gap-2">
                <Input id={id} maxLength={500} invalid={!saved[k] && !text[k]?.trim()} value={text[k] ?? ''} onChange={(e) => setText({ ...text, [k]: e.target.value })} className="min-w-0 flex-1" />
                <IconButton icon="x" label={`Remove ${femaName(k)}`} disabled={busy} onClick={() => act({ type: 'setDeclaration', line: pack.line, key: 'femaValues', value: { [k]: null } }, `${femaName(k)} removed`, { description: 'It comes back when the documents are made again, if the form still asks for it.' })} />
              </div>
            )}
          </Field>
        ))}
      </div>
      <Button busy={busy} disabled={!Object.keys(changed).length} onClick={() => act({ type: 'setDeclaration', line: pack.line, key: 'femaValues', value: changed }, 'FEMA form values saved', { description: 'Make the documents again to put them in the form.' })}>Save the values</Button>
    </div>
  );
}

/** A number with separators, as typed values show once the field loses focus. */
const group = (n: number) => n.toLocaleString('en-US', { maximumFractionDigits: 2 });

function Insurance({ pack, editable }: { pack: Pack; editable: boolean }) {
  const { act, busy } = useWork();
  const cur = pack.declarations.insuranceValue;
  const [text, setText] = useState(cur == null ? '' : group(cur));
  const n = Number(text.replace(/,/g, ''));
  const bad = text.trim() !== '' && (!Number.isFinite(n) || n <= 0);
  return (
    <div className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_14rem]">
      {editable ? (
        <Field label="Insurance value in USD" hint="Enter the value from the insurance declaration. The system does not work it out." error={bad ? 'Enter a number above zero.' : undefined}>
          {(id, d) => (
            <div className="flex flex-wrap gap-2">
              <Input id={id} aria-describedby={d} inputMode="decimal" className="num min-w-0 max-w-56 flex-1" invalid={bad} value={text} onChange={(e) => setText(e.target.value.replace(/[^0-9.,]/g, ''))}
                onBlur={() => { if (text.trim() && !bad) setText(group(n)); }} />
              <Button busy={busy} disabled={bad || (text.trim() === '' ? cur == null : n === cur)}
                onClick={() => act({ type: 'setDeclaration', line: pack.line, key: 'insuranceValue', value: text.trim() === '' ? null : n }, 'Insurance value saved')}>Save</Button>
            </div>
          )}
        </Field>
      ) : <p className="num text-base">{cur == null ? 'Not entered' : usd(cur)}</p>}
      <Fact label="LC amount, for reference"><span className="num">{usd(pack.amount)}</span></Fact>
    </div>
  );
}

function Policy({ pack, editable }: { pack: Pack; editable: boolean }) {
  const { t, act } = useWork();
  const upload = useUpload();
  const id = pack.declarations.policyFileId;
  const onFile = (f: File) => upload.mutate([f, 'insurance_policy', t.id], {
    onSuccess: (mail) => { void act({ type: 'setDeclaration', line: pack.line, key: 'policyFileId', value: mail.fileId ?? mail.id }, 'Insurance policy copy attached', { description: f.name }); },
    onError: notifyError,
  });
  return (
    <div className="flex flex-wrap items-center gap-2">
      {id ? <><Badge tone="ok" icon="check">Attached</Badge><OpenFile id={id} label="Open policy copy" size="sm" /></> : <span className="text-base text-ink-600">No policy copy is attached yet.</span>}
      {editable && <FileButton size="sm" accept=".pdf,.png,.jpg,.jpeg" busy={upload.isPending} onFile={onFile}>{id ? 'Replace policy copy' : 'Upload policy copy'}</FileButton>}
      {editable && id && <Button size="sm" variant="ghost" onClick={() => act({ type: 'setDeclaration', line: pack.line, key: 'policyFileId', value: null }, 'Insurance policy copy removed')}>Remove</Button>}
    </div>
  );
}

export function DeclarationsTab({ pack, editable }: { pack: Pack; editable: boolean }) {
  const { act } = useWork();
  const d = pack.declarations;
  return (
    <Card>
      <CardHeader level={3} title="Declarations" meta="Required on every LC. The documents cannot go to the bank until all four are done." />
      <CardBody flush>
        <Row title="FEMA declaration" ok={d.fema && !femaGaps(pack).length}>
          <p className="mb-2 text-base text-ink-600">The bank's FEMA declaration text is filled with the trade data. Enter the values the form asks for, check it, then confirm it here.</p>
          <FemaValues key={JSON.stringify(d.femaValues)} pack={pack} editable={editable} />
          {editable
            ? <Checkbox checked={d.fema} label="The FEMA declaration is complete" onChange={(v) => act({ type: 'setDeclaration', line: pack.line, key: 'fema', value: v }, v ? 'FEMA declaration marked complete' : 'FEMA declaration marked not complete')} />
            : <p className="text-base">{d.fema ? 'Marked complete.' : 'Not marked complete.'}</p>}
        </Row>
        <Row title="OGL status" ok={!!d.ogl?.trim()}><Ogl key={d.ogl ?? ''} pack={pack} editable={editable} /></Row>
        <Row title="Insurance value" ok={d.insuranceValue != null && d.insuranceValue > 0}><Insurance key={String(d.insuranceValue)} pack={pack} editable={editable} /></Row>
        <Row title="Insurance policy copy" ok={!!d.policyFileId}><Policy pack={pack} editable={editable} /></Row>
      </CardBody>
    </Card>
  );
}
