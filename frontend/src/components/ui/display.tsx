// Purpose: small display pieces used on every screen: badges, state text, confidence chip,
// callouts, empty and error states, skeletons, progress bar, avatar.
import type { ReactNode } from 'react';
import { Progress as BaseProgress } from '@base-ui/react/progress';
import { cn } from '@/lib/cn';
import type { Thresholds, Tone } from '@/api/types';
import { Icon, type IconName } from './Icon';
import { Button } from './Button';

const TONE: Record<Tone, string> = {
  ok: 'bg-ok-soft text-ok border-ok-line',
  warn: 'bg-warn-soft text-warn border-warn-line',
  bad: 'bg-bad-soft text-bad border-bad-line',
  info: 'bg-info-soft text-info border-info-line',
  neutral: 'bg-surface-3 text-ink-600 border-line',
};
const DOT: Record<Tone, string> = { ok: 'bg-ok', warn: 'bg-warn-dot', bad: 'bg-bad', info: 'bg-brand-500', neutral: 'bg-ink-400' };

export function Badge({ tone = 'neutral', icon, children, className }: { tone?: Tone; icon?: IconName; children: ReactNode; className?: string }) {
  return (
    <span className={cn('inline-flex h-6 items-center gap-1 whitespace-nowrap rounded-md border px-2 text-xs font-medium', TONE[tone], className)}>
      {icon && <Icon name={icon} className="size-3.5" />}{children}
    </span>
  );
}

/** Coloured dot plus words, so state never depends on colour alone. */
export function StateText({ tone, children, className }: { tone: Tone; children: ReactNode; className?: string }) {
  const text = { ok: 'text-ok', warn: 'text-warn', bad: 'text-bad', info: 'text-info', neutral: 'text-ink-600' }[tone];
  return (
    <span className={cn('inline-flex items-center gap-1.5 text-sm font-medium', text, className)}>
      <span className={cn('size-2 shrink-0 rounded-full', DOT[tone])} aria-hidden="true" />{children}
    </span>
  );
}

export function confidenceTone(c: number, t: Thresholds): Tone { return c >= t.high ? 'ok' : c >= t.medium ? 'warn' : 'bad'; }

/** The reader's confidence. Once a user has checked the value the chip turns grey: nothing is left to do. */
export function Confidence({ value, thresholds, checked }: { value: number; thresholds: Thresholds; checked?: boolean }) {
  const tone = confidenceTone(value, thresholds);
  const label = tone === 'ok' ? 'High confidence' : tone === 'warn' ? 'Medium confidence' : 'Low confidence';
  return (
    <span title={`${label} (${value}%)`} className={cn('inline-flex h-6 min-w-12 items-center justify-center rounded-md border px-1.5 text-xs font-semibold num', TONE[checked ? 'neutral' : tone])}>
      {value}%<span className="sr-only"> {label}</span>
    </span>
  );
}

export function Callout({ tone = 'info', title, children, action, icon }: { tone?: Tone; title?: ReactNode; children?: ReactNode; action?: ReactNode; icon?: IconName }) {
  const ic: IconName = icon ?? (tone === 'ok' ? 'check' : tone === 'info' || tone === 'neutral' ? 'info' : 'alert');
  return (
    <div className={cn('flex flex-wrap items-start gap-x-3 gap-y-2 rounded-lg border px-4 py-3', TONE[tone])} role={tone === 'bad' ? 'alert' : undefined}>
      <Icon name={ic} className="mt-0.5 size-4.5" />
      <div className="min-w-0 flex-1 text-base text-ink-800">
        {title && <div className={cn('font-semibold', { ok: 'text-ok', warn: 'text-warn', bad: 'text-bad', info: 'text-info', neutral: 'text-ink-950' }[tone])}>{title}</div>}
        {children}
      </div>
      {action && <div className="self-center max-md:basis-full max-md:pl-7">{action}</div>}
    </div>
  );
}

export function Empty({ icon = 'search', title, children, action }: { icon?: IconName; title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center px-6 py-12 text-center">
      <span className="grid size-11 place-items-center rounded-full bg-surface-3 text-ink-500"><Icon name={icon} className="size-5" /></span>
      <div className="mt-3 text-md font-semibold">{title}</div>
      {children && <div className="mt-1 max-w-md text-base text-ink-600">{children}</div>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const msg = error instanceof Error ? error.message : 'Something went wrong while loading.';
  return (
    <Empty icon="alert" title="This could not be loaded" action={onRetry && <Button icon="refresh" onClick={onRetry}>Try again</Button>}>
      {msg}
    </Empty>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn('animate-pulse rounded-md bg-surface-3', className)} aria-hidden="true" />;
}

export function PageSkeleton() {
  return (
    <div className="space-y-4" aria-busy="true" aria-label="Loading">
      <Skeleton className="h-8 w-72" /><Skeleton className="h-4 w-96 max-w-full" />
      <div className="grid gap-4 md:grid-cols-3"><Skeleton className="h-28" /><Skeleton className="h-28" /><Skeleton className="h-28" /></div>
      <Skeleton className="h-72" />
    </div>
  );
}

export function Bar({ value, max = 100, tone = 'info', label }: { value: number; max?: number; tone?: Tone; label: string }) {
  const fill = { ok: 'bg-ok', warn: 'bg-warn-dot', bad: 'bg-bad', info: 'bg-brand-600', neutral: 'bg-ink-400' }[tone];
  return (
    <BaseProgress.Root value={value} max={max} aria-label={label}>
      <BaseProgress.Track className="h-2 overflow-hidden rounded-full bg-surface-3">
        <BaseProgress.Indicator className={cn('h-full rounded-full transition-[width] duration-500 ease-(--ease-out-expo)', fill)} />
      </BaseProgress.Track>
    </BaseProgress.Root>
  );
}

export function Avatar({ initials, className }: { initials: string; className?: string }) {
  return <span className={cn('grid size-8 shrink-0 place-items-center rounded-full bg-brand-100 text-xs font-semibold text-brand-800', className)} aria-hidden="true">{initials}</span>;
}

export function Kbd({ children }: { children: ReactNode }) {
  return <kbd className="rounded border border-line-strong bg-surface px-1.5 font-mono text-xs text-ink-500">{children}</kbd>;
}

export function Mono({ children, className }: { children: ReactNode; className?: string }) {
  return <span className={cn('font-mono text-sm tracking-tight', className)}>{children}</span>;
}
