// Purpose: the one button. Variants carry meaning: primary = the step's main action,
// secondary = other actions, ghost = low-weight, danger = reject or remove (trigger), dangerSolid = the final
// confirm of a destructive action, ok = accept a decision.
// States: hover, focus ring, active, disabled (with reason via title), busy (spinner, blocks clicks).
import { Button as BaseButton } from '@base-ui/react/button';
import type { ComponentProps, ReactNode } from 'react';
import { cn } from '@/lib/cn';
import { Icon, type IconName } from './Icon';

type Variant = 'primary' | 'secondary' | 'ghost' | 'danger' | 'dangerSolid' | 'ok' | 'warn';
const V: Record<Variant, string> = {
  primary: 'bg-brand-600 text-white border-brand-600 hover:bg-brand-700 hover:border-brand-700 active:bg-brand-800',
  secondary: 'bg-surface text-ink-950 border-line-strong hover:bg-surface-2 hover:border-ink-400 active:bg-surface-3',
  ghost: 'bg-transparent text-ink-800 border-transparent hover:bg-surface-3 active:bg-line',
  danger: 'bg-surface text-bad border-bad-line hover:bg-bad-soft active:bg-bad-soft',
  dangerSolid: 'bg-bad text-white border-bad hover:bg-bad-strong hover:border-bad-strong active:bg-bad-strong',
  ok: 'bg-ok text-white border-ok hover:brightness-110 active:brightness-95',
  warn: 'bg-surface text-warn border-warn-line hover:bg-warn-soft',
};

export interface ButtonProps extends Omit<ComponentProps<typeof BaseButton>, 'className'> {
  variant?: Variant; size?: 'sm' | 'md'; icon?: IconName; iconRight?: IconName; busy?: boolean; className?: string; children?: ReactNode;
}

export function Button({ variant = 'secondary', size = 'md', icon, iconRight, busy, className, children, disabled, ...rest }: ButtonProps) {
  return (
    <BaseButton {...rest} disabled={disabled || busy} focusableWhenDisabled
      className={cn(
        'inline-flex shrink-0 select-none items-center justify-center gap-2 whitespace-nowrap rounded-md border font-medium transition-[background-color,border-color,color,filter] duration-150',
        'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-500',
        'data-disabled:cursor-not-allowed',
        // Disabled looks disabled (neutral), never a faded brand colour.
        (variant === 'ghost' ? 'data-disabled:text-ink-400 data-disabled:bg-transparent' : 'data-disabled:bg-surface-3 data-disabled:text-ink-400 data-disabled:border-line'),
        size === 'sm' ? 'h-8 px-2.5 text-sm' : 'h-9 px-3.5 text-base',
        V[variant], className,
      )}>
      {busy ? <span className="size-3.5 animate-spin rounded-full border-2 border-current border-r-transparent" aria-hidden="true" /> : icon && <Icon name={icon} />}
      {children}
      {iconRight && <Icon name={iconRight} />}
      {busy && <span className="sr-only">Working</span>}
    </BaseButton>
  );
}

export function IconButton({ icon, label, className, ...rest }: Omit<ButtonProps, 'children' | 'icon'> & { icon: IconName; label: string }) {
  return (
    <Button {...rest} variant={rest.variant ?? 'ghost'} aria-label={label} title={label} className={cn('w-9 px-0', rest.size === 'sm' && 'w-8', className)}>
      <Icon name={icon} />
    </Button>
  );
}

/** A text-weight action inside sentences and tables. */
export function LinkButton({ className, ...rest }: ComponentProps<'button'>) {
  return <button type="button" {...rest} className={cn('rounded-sm font-medium text-brand-700 hover:text-brand-800 hover:underline underline-offset-[3px]', className)} />;
}
