// Purpose: form controls built on Base UI: labelled field, input, textarea, select, switch,
// checkbox and segmented control. Every control has a visible label or an aria-label.
import { useId, type ComponentProps, type ReactNode } from 'react';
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

export function Select({ value, onChange, options, label, id, className, placeholder }: { value: string; onChange: (v: string) => void; options: Option[]; label?: string; id?: string; className?: string; placeholder?: string }) {
  return (
    <BaseSelect.Root items={options} value={value} onValueChange={(v) => onChange(String(v ?? ''))}>
      <BaseSelect.Trigger id={id} aria-label={label} className={cn(control, 'flex h-9 cursor-default items-center justify-between gap-2 text-left data-popup-open:border-brand-500', className)}>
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
