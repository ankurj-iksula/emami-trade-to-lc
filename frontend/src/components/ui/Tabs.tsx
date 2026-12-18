// Purpose: underline tabs on Base UI Tabs (arrow keys move between tabs, the panel keeps the
// page scroll position). The selected tab is kept in the URL by the caller when it matters.
import type { ReactNode } from 'react';
import { Tabs as T } from '@base-ui/react/tabs';

export interface TabDef { value: string; label: ReactNode; count?: number }

export function Tabs({ value, onChange, tabs, children, label }: { value: string; onChange: (v: string) => void; tabs: TabDef[]; children: ReactNode; label: string }) {
  return (
    <T.Root value={value} onValueChange={(v) => onChange(String(v))}>
      <T.List aria-label={label} className="relative mb-4 flex gap-1 overflow-x-auto overflow-y-hidden border-b border-line">
        {tabs.map((t) => (
          <T.Tab key={t.value} value={t.value}
            className="relative -mb-px inline-flex h-10 shrink-0 items-center gap-2 whitespace-nowrap px-3 text-base font-medium text-ink-600 outline-none transition-colors hover:text-ink-950 data-active:text-ink-950 focus-visible:rounded-sm focus-visible:outline-2 focus-visible:outline-brand-500">
            {t.label}
            {t.count != null && <span className="num rounded-full bg-surface-3 px-1.5 text-xs font-semibold text-ink-600">{t.count}</span>}
          </T.Tab>
        ))}
        <T.Indicator className="absolute bottom-0 left-(--active-tab-left) h-0.5 w-(--active-tab-width) rounded-full bg-brand-600 transition-[left,width] duration-200 ease-(--ease-out-expo)" />
      </T.List>
      {children}
    </T.Root>
  );
}

export function TabPanel({ value, children }: { value: string; children: ReactNode }) {
  return <T.Panel value={value} className="outline-none">{children}</T.Panel>;
}
