// Purpose: the panel container used for every group of content, plus its header and footer.
import type { ReactNode } from 'react';
import { cn } from '@/lib/cn';

export function Card({ children, className, as: As = 'section', ...rest }: { children: ReactNode; className?: string; as?: 'section' | 'div'; 'aria-labelledby'?: string }) {
  return <As {...rest} className={cn('rounded-lg border border-line bg-surface shadow-(--shadow-card)', className)}>{children}</As>;
}

export function CardHeader({ title, meta, actions, id, level = 2 }: { title: ReactNode; meta?: ReactNode; actions?: ReactNode; id?: string; level?: 2 | 3 }) {
  const H = level === 2 ? 'h2' : 'h3';
  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-line px-5 py-3.5">
      <H id={id} className="text-md font-semibold text-ink-950">{title}</H>
      {meta && <div className="text-sm text-ink-500">{meta}</div>}
      {actions && <div className="ml-auto flex items-center gap-2">{actions}</div>}
    </div>
  );
}

export function CardBody({ children, className, flush }: { children: ReactNode; className?: string; flush?: boolean }) {
  return <div className={cn(flush ? '' : 'px-5 py-4', className)}>{children}</div>;
}

export function CardFooter({ children, className }: { children: ReactNode; className?: string }) {
  return <div className={cn('flex flex-wrap items-center gap-3 border-t border-line bg-surface-2 px-5 py-3 text-base', className)}>{children}</div>;
}

/** Label and value pair for read-only facts. */
export function Fact({ label, children, flag }: { label: string; children: ReactNode; flag?: boolean }) {
  return (
    <div className={cn('rounded-md border px-3 py-2', flag ? 'border-warn-line bg-warn-soft' : 'border-line bg-surface-2')}>
      <div className="text-xs text-ink-500">{label}</div>
      <div className={cn('mt-0.5 text-base font-medium', flag && 'text-warn')}>{children}</div>
    </div>
  );
}

export function SectionTitle({ children, aside }: { children: ReactNode; aside?: ReactNode }) {
  return (
    <div className="mb-3 mt-8 flex items-baseline gap-3 first:mt-0">
      <h2 className="text-lg font-semibold">{children}</h2>
      {aside && <div className="text-sm text-ink-500">{aside}</div>}
    </div>
  );
}
