// Purpose: form controls built on Base UI: labelled field, input, textarea, select, switch,
// checkbox and segmented control. Every control has a visible label or an aria-label.
import { useEffect, useId, useState, type ComponentProps, type ReactNode } from 'react';
import { Input as BaseInput } from '@base-ui/react/input';
import { Select as BaseSelect } from '@base-ui/react/select';
import { Switch as BaseSwitch } from '@base-ui/react/switch';
import { Checkbox as BaseCheckbox } from '@base-ui/react/checkbox';
import { ToggleGroup } from '@base-ui/react/toggle-group';
import { Toggle } from '@base-ui/react/toggle';
import { cn } from '@/lib/cn';
import { Icon } from './Icon';

const control = 'w-full rounded-md border border-line-strong bg-surface px-3 text-base text-ink-950 placeholder:text-ink-500 transition-colors hover:border-ink-400 focus:border-brand-500 focus:outline-none focus:ring-3 focus:ring-brand-100 disabled:bg-surface-3 disabled:text-ink-500 read-only:bg-surface-2 aria-invalid:border-bad aria-invalid:ring-bad-soft';

export function Field({ label, hint, error, children, className }: { label: string; hint?: ReactNode; error?: string; className?: string; children: (id: string, describedBy?: string) => ReactNode }) {
  const id = useId();
  const d = error ? id + '-e' : hint ? id + '-h' : undefined;
  return (
    <div className={cn('flex flex-col gap-1.5', className)}>
      <label htmlFor={id} className="text-sm font-medium text-ink-800">{label}</label>
      {children(id, d)}
      {error ? <p id={id + '-e'} className="flex items-center gap-1 text-sm text-bad"><Icon name="alert" className="size-3.5" />{error}</p>
        : hint && <p id={id + '-h'} className="text-sm text-ink-500">{hint}</p>}
    </div>
  );
}

export function Input({ className, invalid, ...rest }: ComponentProps<typeof BaseInput> & { invalid?: boolean; className?: string }) {
  return <BaseInput {...rest} aria-invalid={invalid || undefined} className={cn(control, 'h-9', className)} />;
}

export function Textarea({ className, invalid, ...rest }: ComponentProps<'textarea'> & { invalid?: boolean }) {
  return <textarea {...rest} aria-invalid={invalid || undefined} className={cn(control, 'min-h-24 py-2 leading-relaxed', className)} />;
}

export interface Option { value: string; label: string }

export function Select({ value, onChange, options, label, id, className, placeholder, disabled, 'aria-describedby': describedBy }: { value: string; onChange: (v: string) => void; options: Option[]; label?: string; id?: string; className?: string; placeholder?: string; disabled?: boolean; 'aria-describedby'?: string }) {
  return (
    <BaseSelect.Root items={options} value={value} disabled={disabled} onValueChange={(v) => onChange(String(v ?? ''))}>
      <BaseSelect.Trigger id={id} aria-label={label} aria-describedby={describedBy} className={cn(control, 'data-disabled:bg-surface-3 data-disabled:text-ink-500 flex h-9 cursor-default items-center justify-between gap-2 text-left data-popup-open:border-brand-500', className)}>
        <BaseSelect.Value className="truncate data-placeholder:text-ink-500" placeholder={placeholder} />
        <BaseSelect.Icon><Icon name="chevron-down" className="size-4 text-ink-500" /></BaseSelect.Icon>
      </BaseSelect.Trigger>
      <BaseSelect.Portal>
        <BaseSelect.Positioner className="z-50 outline-none" sideOffset={4} alignItemWithTrigger={false}>
          <BaseSelect.Popup className="max-h-(--available-height) min-w-(--anchor-width) origin-(--transform-origin) overflow-y-auto rounded-lg border border-line bg-surface p-1 shadow-(--shadow-pop) transition-[opacity,scale] duration-150 data-ending-style:scale-95 data-ending-style:opacity-0 data-starting-style:scale-95 data-starting-style:opacity-0">
            <BaseSelect.List>
              {options.map((o) => (
                <BaseSelect.Item key={o.value} value={o.value} className="grid cursor-default grid-cols-[1rem_1fr] items-center gap-2 rounded-md py-2 pl-2 pr-6 text-base outline-none select-none data-highlighted:bg-brand-50 data-highlighted:text-brand-800">
                  <BaseSelect.ItemIndicator className="col-start-1"><Icon name="check" className="size-4 text-brand-600" /></BaseSelect.ItemIndicator>
                  <BaseSelect.ItemText className="col-start-2">{o.label}</BaseSelect.ItemText>
                </BaseSelect.Item>
              ))}
            </BaseSelect.List>
          </BaseSelect.Popup>
        </BaseSelect.Positioner>
      </BaseSelect.Portal>
    </BaseSelect.Root>
  );
}

export function Switch({ checked, onChange, label, disabled }: { checked: boolean; onChange: (v: boolean) => void; label: ReactNode; disabled?: boolean }) {
  return (
    <label className={cn('inline-flex cursor-pointer select-none items-center gap-2.5 text-base', disabled && 'cursor-not-allowed opacity-60')}>
      <BaseSwitch.Root checked={checked} onCheckedChange={onChange} disabled={disabled}
        className="relative inline-flex h-5 w-9 shrink-0 rounded-full border border-line-strong bg-surface-3 p-0.5 transition-colors duration-150 data-checked:border-ok data-checked:bg-ok focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-500">
        <BaseSwitch.Thumb className="size-3.5 rounded-full bg-white shadow-sm transition-transform duration-150 ease-(--ease-out-expo) data-checked:translate-x-4" />
      </BaseSwitch.Root>
      <span>{label}</span>
    </label>
  );
}

export function Checkbox({ checked, onChange, label, srLabel, indeterminate }: { checked: boolean; onChange: (v: boolean) => void; label?: ReactNode; srLabel?: string; indeterminate?: boolean }) {
  const box = (
    <BaseCheckbox.Root checked={checked} indeterminate={indeterminate} onCheckedChange={onChange} aria-label={srLabel}
      className="grid size-4.5 shrink-0 place-items-center rounded border border-line-strong bg-surface transition-colors hover:border-ink-500 data-checked:border-brand-600 data-checked:bg-brand-600 data-indeterminate:border-brand-600 data-indeterminate:bg-brand-600 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-500">
      <BaseCheckbox.Indicator className="text-white"><Icon name={indeterminate ? 'minus' : 'check'} className="size-3.5 stroke-[2.5]" /></BaseCheckbox.Indicator>
    </BaseCheckbox.Root>
  );
  if (!label) return box;
  return <label className="inline-flex cursor-pointer items-center gap-2 text-base">{box}<span>{label}</span></label>;
}

/** A small set of exclusive choices shown side by side (filters, period, format). */
export function Segmented({ value, onChange, options, label }: { value: string; onChange: (v: string) => void; options: (Option & { count?: number })[]; label: string }) {
  return (
    <ToggleGroup value={[value]} onValueChange={(v) => v[0] && onChange(String(v[0]))} aria-label={label}
      className="inline-flex flex-wrap gap-1 rounded-lg bg-surface-3 p-1">
      {options.map((o) => (
        <Toggle key={o.value} value={o.value}
          className="inline-flex h-7 items-center gap-1.5 rounded-md px-2.5 text-sm font-medium text-ink-600 transition-colors hover:text-ink-950 data-pressed:bg-surface data-pressed:text-ink-950 data-pressed:shadow-(--shadow-card) focus-visible:outline-2 focus-visible:outline-brand-500">
          {o.label}{o.count != null && <span className="num text-xs text-ink-500">{o.count}</span>}
        </Toggle>
      ))}
    </ToggleGroup>
  );
}

const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
/** "2025-08-26" shown as "26 Aug 2025". */
export const isoToDmy = (iso: string) => {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso);
  return m ? `${m[3]} ${MON[Number(m[2]) - 1]} ${m[1]}` : iso;
};
/** Reads "26 Aug 2025", "26 August 2025", "26/08/2025", "26-08-2025" or "2025-08-26"; null when it cannot. */
export function parseDate(text: string): string | null {
  const t = text.trim();
  const pad = (n: number) => String(n).padStart(2, '0');
  const ok = (y: number, m: number, d: number) => {
    const dt = new Date(Date.UTC(y, m - 1, d));
    return dt.getUTCFullYear() === y && dt.getUTCMonth() === m - 1 && dt.getUTCDate() === d ? `${y}-${pad(m)}-${pad(d)}` : null;
  };
  let m = /^(\d{4})-(\d{1,2})-(\d{1,2})$/.exec(t);
  if (m) return ok(+m[1], +m[2], +m[3]);
  m = /^(\d{1,2})[/.-](\d{1,2})[/.-](\d{2}|\d{4})$/.exec(t);
  if (m) return ok(m[3].length === 2 ? 2000 + +m[3] : +m[3], +m[2], +m[1]);
  m = /^(\d{1,2})[\s-]+([A-Za-z]{3,9})[\s-,]+(\d{4})$/.exec(t);
  if (m) { const i = MON.findIndex((x) => x.toLowerCase() === m![2].slice(0, 3).toLowerCase()); return i < 0 ? null : ok(+m[3], i + 1, +m[1]); }
  return null;
}

/** A date field that reads and shows dates as "26 Aug 2025" (never the browser's mm/dd/yyyy).
 *  value and onChange use ISO dates ("" when empty). Text that is not a date marks the field invalid. */
export function DateInput({ value, onChange, id, invalid, disabled, className, 'aria-describedby': describedBy, 'aria-label': ariaLabel }: { value: string; onChange: (iso: string) => void; id?: string; invalid?: boolean; disabled?: boolean; className?: string; 'aria-describedby'?: string; 'aria-label'?: string }) {
  const [text, setText] = useState(isoToDmy(value));
  const [bad, setBad] = useState(false);
  useEffect(() => { setText(isoToDmy(value)); setBad(false); }, [value]);
  const commit = () => {
    if (!text.trim()) { setBad(false); if (value) onChange(''); return; }
    const iso = parseDate(text);
    if (!iso) { setBad(true); return; }
    setBad(false); setText(isoToDmy(iso)); if (iso !== value) onChange(iso);
  };
  return (
    <div className={cn('relative', className)}>
      <input id={id} type="text" inputMode="text" autoComplete="off" disabled={disabled} value={text} placeholder="dd Mmm yyyy"
        aria-describedby={describedBy} aria-label={ariaLabel} aria-invalid={invalid || bad || undefined} title={bad ? 'Enter a date such as 26 Aug 2025 or 26/08/2025.' : undefined}
        onChange={(e) => setText(e.target.value)} onBlur={commit} onKeyDown={(e) => { if (e.key === 'Enter') commit(); }}
        className={cn(control, 'h-9 pr-9 num')} />
      <Icon name="calendar" className="pointer-events-none absolute right-3 top-1/2 size-4 -translate-y-1/2 text-ink-500" />
    </div>
  );
}
