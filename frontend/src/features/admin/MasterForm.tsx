// Purpose: the edit form for one master record (supplier, bank, vessel, commodity or port),
// shown in a drawer. Fields are described by FieldDef so each master page only lists its fields.
// Inputs: the row being edited, its field list and the save callback. Output: the saved row.
// Errors: required and custom checks show under each field; server errors show as a toast.
import type { ReactNode } from 'react';
import { Field, Input, Select, Switch, Textarea, Checkbox, type Option } from '@/components/ui/form';
import { cn } from '@/lib/cn';

export type FieldKind = 'text' | 'number' | 'select' | 'switch' | 'textarea' | 'lines' | 'multi';
export interface FieldDef<T> {
  key: keyof T & string; label: string; kind?: FieldKind; options?: Option[]; required?: boolean;
  /** Text for a multi field without options: says which master to fill first. */
  none?: string;
  hint?: ReactNode; readOnly?: boolean; wide?: boolean; min?: number; max?: number;
  validate?: (value: unknown, row: T) => string | undefined;
}

type Draft = Record<string, unknown>;

function check<T>(f: FieldDef<T>, draft: Draft): string | undefined {
  const v = draft[f.key];
  if (f.required && (v == null || (typeof v === 'string' && !v.trim()) || (Array.isArray(v) && !v.length))) return `Please enter the ${f.label.replace(/\b[A-Z][a-z]+\b/g, (w) => w.toLowerCase())}.`;
  if (f.kind === 'number' && typeof v === 'number') {
    if (Number.isNaN(v)) return 'Please enter a number.';
    if (f.min != null && v < f.min) return `The lowest allowed value is ${f.min}.`;
    if (f.max != null && v > f.max) return `The highest allowed value is ${f.max}.`;
  }
  return f.validate?.(v, draft as T);
}

/** Validates every field; returns the errors by field key (empty when the form is valid). */
export function validateAll<T>(fields: FieldDef<T>[], draft: Draft) {
  const errs: Record<string, string> = {};
  for (const f of fields) { const e = check(f, draft); if (e) errs[f.key] = e; }
  return errs;
}

export function MasterForm<T>({ fields, draft, setDraft, errors }: { fields: FieldDef<T>[]; draft: Draft; setDraft: (d: Draft) => void; errors: Record<string, string> }) {
  const set = (k: string, v: unknown) => setDraft({ ...draft, [k]: v });
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      {fields.map((f) => (
        <FieldControl key={f.key} f={f} value={draft[f.key]} onChange={(v) => set(f.key, v)} error={errors[f.key]} />
      ))}
    </div>
  );
}

/** The record as plain text, for users who may view the masters but not change them. */
export function MasterView<T>({ fields, draft }: { fields: FieldDef<T>[]; draft: Draft }) {
  const text = (f: FieldDef<T>): ReactNode => {
    const v = draft[f.key];
    if (f.kind === 'switch') return v ? 'Yes' : 'No';
    if (f.kind === 'select') return f.options?.find((o) => o.value === String(v ?? ''))?.label ?? (v ? String(v) : null);
    if (f.kind === 'multi') return ((v as string[] | undefined) ?? []).map((x) => f.options?.find((o) => o.value === x)?.label ?? x).join(', ') || null;
    if (f.kind === 'lines') { const l = ((v as string[] | undefined) ?? []).filter((x) => x.trim()); return l.length ? <ol className="list-decimal space-y-0.5 pl-5">{l.map((x, i) => <li key={i}>{x}</li>)}</ol> : null; }
    if (f.kind === 'number') return typeof v === 'number' && !Number.isNaN(v) ? String(v) : null;
    return typeof v === 'string' && v.trim() ? v : null;
  };
  return (
    <dl className="grid gap-x-6 gap-y-4 sm:grid-cols-2">
      {fields.map((f) => {
        const wide = f.wide || f.kind === 'textarea' || f.kind === 'lines' || f.kind === 'multi';
        const t = text(f);
        return (
          <div key={f.key} className={cn('min-w-0', wide && 'sm:col-span-2')}>
            <dt className="text-sm text-ink-500">{f.label}</dt>
            <dd className={cn('mt-0.5 whitespace-pre-line break-words text-base', t == null && 'text-ink-500')}>{t ?? 'Not recorded'}</dd>
          </div>
        );
      })}
    </dl>
  );
}

function FieldControl<T>({ f, value, onChange, error }: { f: FieldDef<T>; value: unknown; onChange: (v: unknown) => void; error?: string }) {
  const kind = f.kind ?? 'text';
  const wide = f.wide || kind === 'textarea' || kind === 'lines' || kind === 'multi';
  if (kind === 'switch') {
    return <div className={cn('flex items-end pb-2', wide && 'sm:col-span-2')}><Switch checked={!!value} onChange={onChange} label={f.label} disabled={f.readOnly} /></div>;
  }
  if (kind === 'multi') {
    const list = (value as string[] | undefined) ?? [];
    return (
      <fieldset className="sm:col-span-2">
        <legend className="text-sm font-medium text-ink-800">{f.label}</legend>
        {f.hint && <p className="mt-0.5 text-sm text-ink-500">{f.hint}</p>}
        <div className="mt-2 grid grid-cols-2 gap-x-4 gap-y-2 rounded-md border border-line p-3 sm:grid-cols-3">
          {f.options?.map((o) => (
            <Checkbox key={o.value} label={o.label} checked={list.includes(o.value)}
              onChange={(c) => onChange(c ? [...list, o.value] : list.filter((x) => x !== o.value))} />
          ))}
          {!f.options?.length && <p className="col-span-full text-sm text-ink-600">{f.none ?? 'Nothing to choose from yet.'}</p>}
        </div>
        {error && <p className="mt-1.5 text-sm text-bad">{error}</p>}
      </fieldset>
    );
  }
  return (
    <Field label={f.label + (f.required || f.readOnly || kind === 'select' ? '' : ' (optional)')} hint={f.hint} error={error} className={cn(wide && 'sm:col-span-2')}>
      {(id, d) => {
        if (kind === 'select') return <Select id={id} value={String(value ?? '')} onChange={onChange} options={f.options ?? []} label={f.label} />;
        if (kind === 'textarea') return <Textarea id={id} aria-describedby={d} value={String(value ?? '')} invalid={!!error} readOnly={f.readOnly} onChange={(e) => onChange(e.target.value)} />;
        if (kind === 'lines') {
          return <Textarea id={id} aria-describedby={d} value={((value as string[] | undefined) ?? []).join('\n')} invalid={!!error} readOnly={f.readOnly}
            onChange={(e) => onChange(e.target.value.split('\n'))} />;
        }
        if (kind === 'number') {
          return <Input id={id} aria-describedby={d} type="number" inputMode="decimal" className="num" value={value == null || Number.isNaN(value) ? '' : String(value)}
            invalid={!!error} readOnly={f.readOnly} min={f.min} max={f.max} step="any" onChange={(e) => onChange(e.target.value === '' ? NaN : Number(e.target.value))} />;
        }
        return <Input id={id} aria-describedby={d} value={String(value ?? '')} invalid={!!error} readOnly={f.readOnly} onChange={(e) => onChange(e.target.value)} />;
      }}
    </Field>
  );
}

/** Cleans the draft before saving: trims text and drops blank lines in list fields. */
export function cleanDraft<T>(fields: FieldDef<T>[], draft: Draft): T {
  const out: Draft = { ...draft };
  for (const f of fields) {
    const v = out[f.key];
    if (typeof v === 'string') out[f.key] = v.trim();
    if (f.kind === 'lines' && Array.isArray(v)) out[f.key] = (v as string[]).map((x) => x.trim()).filter(Boolean);
  }
  return out as T;
}

