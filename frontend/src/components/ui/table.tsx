// Purpose: table primitives for lists up to a few hundred rows (AG Grid is used for the larger
// registers). On phones each row turns into a card: cells show their column name from data-label.
import { useEffect, useRef, useState, type ComponentProps, type ReactNode } from 'react';
import { cn } from '@/lib/cn';
import { Icon } from './Icon';

/** scroll: for a wide table that must scroll sideways. The first column stays in place and a fade
 *  on the right edge shows that more columns follow, only while there are more. */
export function Table({ children, className, label, scroll }: { children: ReactNode; className?: string; label: string; scroll?: boolean }) {
  const table = <table aria-label={label} className={cn('w-full border-collapse text-left text-base max-md:block', scroll && 'table-scroll', className)}>{children}</table>;
  if (!scroll) return <div className="overflow-x-auto max-md:overflow-visible">{table}</div>;
  return <ScrollBox>{table}</ScrollBox>;
}

function ScrollBox({ children }: { children: ReactNode }) {
  const box = useRef<HTMLDivElement>(null);
  const [more, setMore] = useState(false);
  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const check = () => setMore(el.scrollWidth - el.clientWidth - el.scrollLeft > 1);
    const seen = new ResizeObserver(check);
    seen.observe(el);
    if (el.firstElementChild) seen.observe(el.firstElementChild);
    el.addEventListener('scroll', check, { passive: true });
    return () => { seen.disconnect(); el.removeEventListener('scroll', check); };
  }, []);
  return (
    <div className="relative">
      <div ref={box} className="overflow-x-auto max-md:overflow-visible">{children}</div>
      {more && <div aria-hidden="true" className="pointer-events-none absolute inset-y-0 right-0 w-10 bg-linear-to-l from-surface to-transparent max-md:hidden" />}
    </div>
  );
}

export function THead({ children }: { children: ReactNode }) {
  return <thead className="max-md:hidden"><tr className="border-b border-line bg-surface-2">{children}</tr></thead>;
}

export function Th({ children, num, className, sort, onSort }: { children?: ReactNode; num?: boolean; className?: string; sort?: 'asc' | 'desc' | null; onSort?: () => void }) {
  const base = cn('h-10 whitespace-nowrap px-4 text-sm font-medium text-ink-600 first:pl-5 last:pr-5', num && 'text-right', className);
  if (!onSort) return <th scope="col" className={base}>{children}</th>;
  return (
    <th scope="col" className={base} aria-sort={sort === 'asc' ? 'ascending' : sort === 'desc' ? 'descending' : 'none'}>
      <button type="button" onClick={onSort} className={cn('group inline-flex items-center gap-1 rounded-sm hover:text-ink-950', sort && 'text-ink-950')}>
        {children}
        <Icon name="chevron-down" className={cn('size-3.5 transition-transform', !sort && 'opacity-0 group-hover:opacity-60 group-focus-visible:opacity-60', sort === 'asc' && 'rotate-180')} />
      </button>
    </th>
  );
}

export function TBody({ children }: { children: ReactNode }) {
  return <tbody className="max-md:block max-md:space-y-2 max-md:p-3">{children}</tbody>;
}

export function TFoot({ children }: { children: ReactNode }) {
  return <tfoot className="max-md:block"><tr className="border-t-2 border-line-strong bg-surface-2 font-semibold max-md:flex max-md:flex-wrap max-md:gap-x-4 max-md:px-4 max-md:py-3">{children}</tr></tfoot>;
}

type Tone = 'warn' | 'bad' | 'ok' | 'selected' | undefined;
export function Tr({ children, tone, onClick, className, ...rest }: ComponentProps<'tr'> & { tone?: Tone }) {
  return (
    <tr {...rest} onClick={onClick}
      className={cn('border-b border-line last:border-b-0 max-md:block max-md:rounded-lg max-md:border max-md:p-3 max-md:last:border-b',
        tone === 'warn' && 'bg-warn-soft/40', tone === 'bad' && 'bg-bad-soft/60', tone === 'ok' && 'bg-ok-soft/50', tone === 'selected' && 'bg-brand-50',
        onClick && 'cursor-pointer hover:bg-surface-2', className)}>
      {children}
    </tr>
  );
}

export function Td({ children, label, num, className, strong, colSpan }: { children?: ReactNode; label?: string; num?: boolean; className?: string; strong?: boolean; colSpan?: number }) {
  return (
    <td colSpan={colSpan} data-label={label}
      className={cn('px-4 py-3 align-top first:pl-5 last:pr-5', num && 'num whitespace-nowrap text-right', strong && 'font-medium text-ink-950',
        'max-md:flex max-md:gap-3 max-md:px-0 max-md:py-1 max-md:first:pl-0 max-md:last:pr-0 max-md:text-left max-md:before:w-28 max-md:before:shrink-0 max-md:before:text-sm max-md:before:text-ink-500 max-md:before:content-[attr(data-label)]', className)}>
      {children}
    </td>
  );
}
