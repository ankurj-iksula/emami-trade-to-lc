// Purpose: the step bar for one trade. Each step shows its number, name and state in words
// (done, open, waiting, not yet open); the timeline sits at the end. Keyboard: Tab and Enter.
import { STEP_NAMES } from '@/api/domain';
import type { StepNo } from '@/api/types';
import { Icon } from '@/components/ui/Icon';
import { cn } from '@/lib/cn';
import { useWork } from './context';

const STATE = { done: 'Done', active: 'Open', waiting: 'Waiting', skipped: 'Skipped' } as const;

export function Stepper({ active, onSelect }: { active: StepNo | 6; onSelect: (s: StepNo | 6) => void }) {
  const { t } = useWork();
  const items: (StepNo | 6)[] = [1, 2, 3, 4, 5, 6];
  return (
    <nav aria-label="Trade steps" className="overflow-x-auto rounded-lg border border-line bg-surface shadow-(--shadow-card)">
      <ol className="grid min-w-[760px] grid-cols-[repeat(5,minmax(0,1fr))_auto]">
        {items.map((s) => {
          const st = s === 6 ? undefined : t.status[s];
          const on = s === active;
          return (
            <li key={s} className="relative border-r border-line last:border-r-0">
              <button type="button" onClick={() => onSelect(s)} aria-current={on ? 'step' : undefined}
                className={cn('flex h-full w-full items-center gap-3 px-4 py-3 text-left transition-colors', on ? 'bg-brand-50' : 'hover:bg-surface-2')}>
                <span className={cn('grid size-7 shrink-0 place-items-center rounded-full text-xs font-semibold',
                  s === 6 ? 'bg-surface-3 text-ink-600' : st === 'done' ? 'bg-ok text-white' : st === 'active' ? 'bg-brand-600 text-white' : st === 'waiting' ? 'bg-warn-soft text-warn ring-1 ring-warn-line' : 'bg-surface-3 text-ink-500')}>
                  {s === 6 ? <Icon name="history" className="size-3.5" /> : st === 'done' ? <Icon name="check" className="size-3.5 stroke-[2.5]" /> : st === 'waiting' ? <Icon name="clock" className="size-3.5" /> : !st ? <Icon name="lock" className="size-3.5" /> : s}
                </span>
                <span className="min-w-0">
                  <span className={cn('block text-sm font-medium leading-snug', on ? 'text-brand-800' : st ? 'text-ink-950' : 'text-ink-500')}>{s === 6 ? 'Timeline' : STEP_NAMES[s]}</span>
                  <span className="block text-xs text-ink-500">{s === 6 ? 'History and log' : st ? STATE[st] : 'Not yet open'}</span>
                </span>
              </button>
              {on && <span className="absolute inset-x-0 bottom-0 h-0.5 bg-brand-600" aria-hidden="true" />}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
