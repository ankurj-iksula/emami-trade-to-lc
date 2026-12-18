// Purpose: the choice of which column of finance's Excel file is which. The user picks the sheet and the row with the
// column names, then one column for each value. The system keeps the choice and reads every later version with it.
// The screen comes when the format is new or has changed, and a user can open it again to correct a wrong choice.
// Two header rows: the server puts the group name in front of a column name that repeats ("Letter of Credit / Rate").
// Roles: Treasury and Finance. Scope: decisions D31, D43. A suggestion is shown as one, and a person saves it.
import { useState } from 'react';
import { usePlanAction } from '@/api';
import type { PlanColumns } from '@/api/types';
import { Button } from '@/components/ui/Button';
import { Card, CardBody, CardFooter, CardHeader } from '@/components/ui/Card';
import { Callout } from '@/components/ui/display';
import { Field, Select } from '@/components/ui/form';
import { notify, notifyError } from '@/components/ui/toast';
import { cn } from '@/lib/cn';
import { plural } from '@/lib/format';
import { andList } from './shared';

const plain = (a: string) => a.trim().toLowerCase().replace(/\s+/g, ' ');
const same = (a: string, b: string) => plain(a) === plain(b);
const letter = (i: number): string => (i >= 26 ? letter(Math.floor(i / 26) - 1) : '') + String.fromCharCode(65 + (i % 26));
const filled = (r: string[] | undefined) => (r ?? []).filter((c) => c.trim()).length;
/** The row that looks most like column names: the first one with the most filled cells. */
const firstGuess = (rows: string[][]) => rows.reduce((best, r, i) => (filled(r) > filled(rows[best]) ? i : best), 0);

/** True when every column of an earlier choice is still in that row of the file. */
const fits = (c: PlanColumns, m: PlanColumns['saved']) => { const r = m && c.sheets.find((s) => s.name === m.sheet)?.titles[m.headerRow - 1]; return !!r && Object.values(m.columns).every((v) => r.some((t) => same(t, v))); };

/** correct: the file is already in use, and the user changes a wrong choice. */
export function ColumnChoice({ c, correct = false, onDone }: { c: PlanColumns; correct?: boolean; onDone: () => void }) {
  const act = usePlanAction();
  // A saved choice of an earlier file format does not fit any more. Its row number would be wrong here too.
  const first = fits(c, c.saved) ? c.saved : c.suggested;
  const start = c.sheets.find((s) => s.name === first?.sheet) ?? c.sheets[0];
  const [sheet, setSheet] = useState(start?.name ?? '');
  const now = c.sheets.find((s) => s.name === sheet), rows = now?.rows ?? [];
  const [head, setHead] = useState(() => (first && start ? Math.max(0, Math.min(first.headerRow - 1, start.rows.length - 1)) : firstGuess(start?.rows ?? [])));
  const [pick, setPick] = useState<Record<string, string>>((first ?? c.saved)?.columns ?? {});
  const [tried, setTried] = useState(false);

  /** The column names of the chosen row, with the group name in front of a name that repeats. */
  const names = now?.titles[head] ?? rows[head] ?? [];
  const titles = names.map((t, i) => ({ title: t.trim(), i })).filter((t, n, all) => t.title && all.findIndex((x) => same(x.title, t.title)) === n);
  const inFile = (v: string | undefined) => titles.find((t) => v && same(t.title, v))?.title ?? '';
  const chosen: Record<string, string> = Object.fromEntries(c.fields.map((f) => [f.key, inFile(pick[f.key])]).filter(([, v]) => v));
  const gaps = c.fields.filter((f) => f.needed && !chosen[f.key]).map((f) => f.label);
  const noValue = !chosen.rate && !chosen.value;
  // Excel files often carry many empty columns on the right. They are not shown.
  const width = Math.max(1, ...rows.map((r) => r.reduce((last, x, i) => (x.trim() ? i + 1 : last), 0)));
  const cell = (v: string | undefined) => v?.replace(/ 00:00:00$/, '');
  const used = (i: number) => c.fields.find((f) => chosen[f.key] && same(chosen[f.key] ?? '', names[i] ?? ''))?.label;

  const save = () => {
    setTried(true);
    if (gaps.length || noValue) return;
    act.mutate({ type: 'mapColumns', version: c.version, sheet, headerRow: head + 1, columns: chosen }, {
      onSuccess: (p) => { notify('The plan is read with your columns', { description: p.message ?? `${plural(p.lines.length, 'LC line')} in the list. Later files in the same format are read without a question.` }); onDone(); },
      onError: notifyError,
    });
  };
  if (!c.sheets.some((s) => s.rows.length)) return <Callout tone="bad" title="This file has no rows" action={<Button size="sm" onClick={onDone}>Close</Button>}>{`The system found no rows in ${c.file}. Ask finance to send the plan again as an Excel file.`}</Callout>;

  return (
    <Card>
      <CardHeader title={correct ? 'Correct the columns of the LC plan' : 'Choose the columns of the LC plan'} meta={c.file} />
      <CardBody className="space-y-6">
        <p className="max-w-3xl text-base text-ink-600">{correct ? 'The LC plan was read with the columns below. Change a wrong one and save. The system then reads the file again, and later files in the same format too.'
          : 'This file has a format that the system does not know yet. Show it once which column is which. Every later file in the same format is then read without a question.'}</p>
        {first && first === c.suggested && <Callout tone="info" title="The system has suggested the columns">Please compare them with the rows of the file, and change what is wrong.</Callout>}
        {c.missing.length > 0 && <Callout tone="warn" title="The format of the file has changed">{`These columns are not in the new file any more: ${andList(c.missing)}. Choose the new column for each of them.`}</Callout>}
        <section aria-labelledby="cc-1">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div><h3 id="cc-1" className="text-md font-semibold">1. Click the row with the column names</h3><p className="text-sm text-ink-500">The rows below it are read as LC lines. With two rows of names, click the lower one.</p></div>
            {c.sheets.length > 1 && <div className="w-56"><Select label="Sheet" value={sheet} onChange={(v) => { setSheet(v); setHead(firstGuess(c.sheets.find((s) => s.name === v)?.rows ?? [])); }} options={c.sheets.map((s) => ({ value: s.name, label: s.name }))} /></div>}
          </div>
          <div className="mt-3 overflow-auto rounded-md border border-line" tabIndex={0} role="group" aria-label="The first rows of the file">
            <table className="w-full border-collapse text-left text-sm">
              <thead><tr className="bg-surface-2 text-xs text-ink-500"><th scope="col" className="w-12 px-2 py-1.5 font-medium">Row</th>{Array.from({ length: width }, (_, i) => <th key={i} scope="col" className="whitespace-nowrap px-3 py-1.5 font-medium">{used(i) ? <span className="font-semibold text-brand-700">{used(i)}</span> : letter(i)}</th>)}</tr></thead>
              <tbody>{rows.map((r, n) => (
                <tr key={n} onClick={() => setHead(n)} className={cn('cursor-pointer border-t border-line hover:bg-surface-2', n === head && 'bg-brand-50 font-semibold text-ink-950', n < head && 'text-ink-500')}>
                  <td className="px-2 py-1"><button type="button" aria-pressed={n === head} aria-label={`Row ${n + 1} has the column names`} className={cn('num grid h-7 w-8 place-items-center rounded border', n === head ? 'border-brand-600 bg-brand-600 text-white' : 'border-line bg-surface text-ink-600')}>{n + 1}</button></td>
                  {Array.from({ length: width }, (_, i) => <td key={i} className="max-w-56 truncate whitespace-nowrap px-3 py-1.5" title={cell(r[i])}>{cell(r[i])}</td>)}
                </tr>))}</tbody>
            </table>
          </div>
        </section>
        <section aria-labelledby="cc-2">
          <h3 id="cc-2" className="text-md font-semibold">2. Choose the column for each value</h3>
          <p className="text-sm text-ink-500">Choose the rate, the LC value or both. Leave a value empty when the file does not have it.</p>
          <div className="mt-3 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {c.fields.map((f) => {
              const money = f.key === 'rate' || f.key === 'value';
              const bad = tried && (f.needed ? !chosen[f.key] : money && noValue);
              return (
                <Field key={f.key} label={f.needed || money ? f.label : `${f.label} (optional)`} error={bad ? (money ? 'Choose the rate or the LC value.' : 'Choose a column.') : undefined}>{(id, d) => (
                  <Select id={id} aria-describedby={d} value={chosen[f.key] ?? ''} onChange={(v) => setPick((p) => ({ ...p, [f.key]: v }))} options={[{ value: '', label: 'Not chosen' }, ...titles.map((t) => ({ value: t.title, label: `${letter(t.i)}: ${t.title}` }))]} />)}
                </Field>);
            })}
          </div>
        </section>
      </CardBody>
      <CardFooter>
        <span className="min-w-56 flex-1 text-ink-600" aria-live="polite">{gaps.length || noValue ? `Still to choose: ${andList([...gaps, ...(noValue ? ['Rate or LC value'] : [])])}.` : 'All needed columns are chosen.'}</span>
        <Button onClick={onDone}>{correct ? 'Cancel' : 'Later'}</Button><Button variant="primary" icon="check" busy={act.isPending} onClick={save}>Save and read the plan</Button>
      </CardFooter>
    </Card>
  );
}
