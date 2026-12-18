// Purpose: one-series bar chart on ECharts (tree-shaken: bar, grid, tooltip, SVG renderer only),
// with a "Show as table" switch so the figures are never only in the picture.
// Inputs: labelled values and a value formatter. Output: the chart or a table of the same data.
// Scope: colours come from theme.css tokens; one hue only, so no legend is needed.
import { useEffect, useRef, useState } from 'react';
import * as echarts from 'echarts/core';
import { BarChart as Bars } from 'echarts/charts';
import { GridComponent, TooltipComponent } from 'echarts/components';
import { SVGRenderer } from 'echarts/renderers';
import { LinkButton } from '@/components/ui/Button';
import { cn } from '@/lib/cn';

echarts.use([Bars, GridComponent, TooltipComponent, SVGRenderer]);

export interface Datum { label: string; value: number; note?: string }

const css = (name: string) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

export function BarChart({ title, data, format, label, horizontal, height = 260, integer }: { title: string; data: Datum[]; format: (v: number) => string; label: string; horizontal?: boolean; height?: number; integer?: boolean }) {
  const ref = useRef<HTMLDivElement>(null);
  const [table, setTable] = useState(false);

  useEffect(() => {
    if (table || !ref.current) return;
    const chart = echarts.init(ref.current, undefined, { renderer: 'svg' });
    const ink = css('--color-ink-600'), line = css('--color-line'), bar = css('--color-brand-600');
    const cats = data.map((d) => d.label);
    const valueAxis = { type: 'value' as const, minInterval: integer ? 1 : undefined, axisLabel: { color: ink, fontSize: 12, formatter: (v: number) => format(v) }, splitLine: { lineStyle: { color: line } } };
    const catAxis = { type: 'category' as const, data: cats, inverse: horizontal, axisTick: { show: false }, axisLine: { lineStyle: { color: line } }, axisLabel: { color: ink, fontSize: 12, interval: 0 } };
    chart.setOption({
      animationDuration: 400, animationEasing: 'cubicOut',
      textStyle: { fontFamily: css('--font-sans') },
      grid: { left: 8, right: horizontal ? 72 : 8, top: 16, bottom: 8, containLabel: true },
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' }, backgroundColor: css('--color-surface'), borderColor: line, textStyle: { color: css('--color-ink-950'), fontSize: 13 },
        formatter: (ps: unknown) => { const p = (ps as { dataIndex: number }[])[0]; const d = data[p.dataIndex]; return `<b>${d.label}</b><br/>${format(d.value)}${d.note ? `<br/><span style="color:${ink}">${d.note}</span>` : ''}`; } },
      xAxis: horizontal ? valueAxis : catAxis,
      yAxis: horizontal ? catAxis : valueAxis,
      series: [{
        type: 'bar', data: data.map((d) => d.value), barMaxWidth: horizontal ? 18 : 36, itemStyle: { color: bar, borderRadius: horizontal ? [0, 4, 4, 0] : [4, 4, 0, 0] },
        emphasis: { itemStyle: { color: css('--color-brand-700') } },
        label: { show: true, position: horizontal ? 'right' : 'top', color: ink, fontSize: 12, formatter: (p: { value: unknown }) => (Number(p.value) ? format(Number(p.value)) : '') },
      }],
    });
    const ro = new ResizeObserver(() => chart.resize());
    ro.observe(ref.current);
    return () => { ro.disconnect(); chart.dispose(); };
  }, [data, format, horizontal, table, integer]);

  return (
    <div>
      <div className="mb-2 flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <h3 className="text-base font-medium">{title}</h3>
        <LinkButton className="text-sm" onClick={() => setTable(!table)}>{table ? 'Show as chart' : 'Show as table'}</LinkButton>
      </div>
      {table ? (
        <table className="w-full text-base" aria-label={label}>
          <tbody>
            {data.map((d) => (
              <tr key={d.label} className="border-b border-line last:border-b-0">
                <th scope="row" className="py-2 pr-4 text-left font-normal">{d.label}{d.note && <span className="block text-sm text-ink-500">{d.note}</span>}</th>
                <td className="num py-2 text-right font-medium">{format(d.value)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <div ref={ref} role="img" aria-label={`${label}: ${data.map((d) => `${d.label} ${format(d.value)}`).join(', ')}`} className={cn('w-full')} style={{ height }} />
      )}
    </div>
  );
}
