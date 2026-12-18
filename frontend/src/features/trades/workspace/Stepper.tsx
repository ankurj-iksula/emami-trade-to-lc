// Purpose: the step bar for one trade. Five equal cells show each step's number, name and state in
// words; the timeline is a separate button at the end, because it is not a step. On phones the bar
// is one line with a step picker. Keyboard: Tab and Enter.
import { STEP_NAMES } from '@/api/domain';
import type { StepNo } from '@/api/types';
import { Button } from '@/components/ui/Button';
import { Select } from '@/components/ui/form';
import { Icon } from '@/components/ui/Icon';
import { cn } from '@/lib/cn';
import { useWork } from './context';

const STATE = { done: 'Done', active: 'Open', waiting: 'Waiting', skipped: 'Skipped' } as const;
const STEPS: StepNo[] = [1, 2, 3, 4, 5];

export function Stepper({ active, onSelect }: { active: StepNo | 6; onSelect: (s: StepNo | 6) => void }) {
  const { t } = useWork();
  const word = (s: StepNo) => { const st = t.status[s]; return st ? STATE[st] : s > 3 ? 'Can be prepared' : 'Not yet open'; };
  return (
    <nav aria-label="Trade steps" className="rounded-lg border border-line bg-surface shadow-(--shadow-card)">
      <div className="flex items-center gap-3 px-4 py-3 md:hidden">
        <span className="min-w-0 flex-1 text-sm font-medium text-ink-950">{active === 6 ? 'Timeline' : `Step ${active} of 5, ${word(active).toLowerCase()}`}</span>
        <Select label="Go to step" className="w-44" value={String(active)} onChange={(v) => onSelect(Number(v) as StepNo | 6)}
          options={[...STEPS.map((s) => ({ value: String(s), label: `${s}. ${STEP_NAMES[s]}` })), { value: '6', label: 'Timeline' }]} />
      </div>
      <div className="hidden items-stretch md:flex">
        <ol className="grid min-w-0 flex-1 grid-cols-5">
          {STEPS.map((s) => {
            const st = t.status[s];
            const on = s === active;
            return (
              <li key={s} className="relative border-r border-line">
                <button type="button" onClick={() => onSelect(s)} aria-current={on ? 'step' : undefined}
                  className={cn('flex h-full w-full items-center gap-2 px-2.5 py-3 text-left transition-colors first:rounded-l-lg', on ? 'bg-brand-50' : 'hover:bg-surface-2')}>
                  <span className={cn('num grid size-6 shrink-0 place-items-center rounded-full text-xs font-semibold',
                    st === 'done' ? 'bg-ok text-white' : st === 'active' ? 'bg-brand-600 text-white' : st === 'waiting' ? 'bg-warn-soft text-warn ring-1 ring-warn-line' : 'bg-surface-3 text-ink-500')}>
                    {st === 'done' ? <Icon name="check" className="size-3.5 stroke-[2.5]" /> : st === 'waiting' ? <Icon name="clock" className="size-3.5" /> : !st && s < 4 ? <Icon name="lock" className="size-3.5" /> : s}
                  </span>
                  <span className="min-w-0">
                    <span className={cn('block truncate text-sm font-medium leading-5', on ? 'text-brand-800' : st || s > 3 ? 'text-ink-950' : 'text-ink-500')} title={STEP_NAMES[s]}>{STEP_NAMES[s]}</span>
                    <span className="block text-xs leading-4 text-ink-500">{word(s)}</span>
                  </span>
                </button>
                {on && <span className="absolute inset-x-0 bottom-0 h-0.5 bg-brand-600" aria-hidden="true" />}
              </li>
            );
          })}
        </ol>
        <div className={cn('relative flex items-center px-1.5', active === 6 && 'bg-brand-50')}>
          <Button variant="ghost" icon="history" aria-current={active === 6 ? 'page' : undefined} className={cn(active === 6 && 'text-brand-800')} onClick={() => onSelect(6)}>Timeline</Button>
          {active === 6 && <span className="absolute inset-x-0 bottom-0 h-0.5 bg-brand-600" aria-hidden="true" />}
        </div>
      </div>
    </nav>
  );
}
