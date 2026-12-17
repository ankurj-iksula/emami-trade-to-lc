// Purpose: one-series bar chart on ECharts (tree-shaken: bar, grid, tooltip, SVG renderer only),
// with a "Show as table" switch so the figures are never only in the picture.
// Inputs: labelled values and a value formatter. Output: the chart or a table of the same data.
// Scope: colours come from theme.css tokens; one hue only, so no legend is needed.
import { useEffect, useRef, useState } from 'react';
import * as echarts from 'echarts/core';
import { BarChart as Bars } from 'echarts/charts';
import { GridComponent, TooltipComponent } from 'echarts/components';
import { SVGRenderer } from 'echarts/renderers';
import { cn } from '@/lib/cn';

echarts.use([Bars, GridComponent, TooltipComponent, SVGRenderer]);

export interface Datum { label: string; value: number; note?: string }

const css = (name: string, fallback: string) => getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback;

export function BarChart({ data, format, label, horizontal, height = 260, integer }: { data: Datum[]; format: (v: number) => string; label: string; horizontal?: boolean; height?: number; integer?: boolean }) {
  const ref = useRef<HTMLDivElement>(null);
  const [table, setTable] = useState(false);

  useEffect(() => {
    if (table || !ref.current) return;
    const chart = echarts.init(ref.current, undefined, { renderer: 'svg' });
    const ink = css('--color-ink-600', '#465264'), line = css('--color-line', '#e2e6eb'), bar = css('--color-brand-600', '#1f5ca6');
    const cats = data.map((d) => d.label);
    const valueAxis = { type: 'value' as const, minInterval: integer ? 1 : undefined, axisLabel: { color: ink, fontSize: 12, formatter: (v: number) => format(v) }, splitLine: { lineStyle: { color: line } } };
    const catAxis = { type: 'category' as const, data: cats, inverse: horizontal, axisTick: { show: false }, axisLine: { lineStyle: { color: line } }, axisLabel: { color: ink, fontSize: 12, interval: 0 } };
    chart.setOption({
      animationDuration: 400, animationEasing: 'cubicOut',
      textStyle: { fontFamily: css('--font-sans', 'sans-serif') },
      grid: { left: 8, right: horizontal ? 72 : 8, top: 16, bottom: 8, containLabel: true },
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' }, backgroundColor: '#fff', borderColor: line, textStyle: { color: css('--color-ink-950', '#121a26'), fontSize: 13 },
        formatter: (ps: unknown) => { const p = (ps as { dataIndex: number }[])[0]; const d = data[p.dataIndex]; return `<b>${d.label}</b><br/>${format(d.value)}${d.note ? `<br/><span style="color:${ink}">${d.note}</span>` : ''}`; } },
      xAxis: horizontal ? valueAxis : catAxis,
      yAxis: horizontal ? catAxis : valueAxis,
      series: [{
        type: 'bar', data: data.map((d) => d.value), barMaxWidth: horizontal ? 18 : 36, itemStyle: { color: bar, borderRadius: horizontal ? [0, 4, 4, 0] : [4, 4, 0, 0] },
        emphasis: { itemStyle: { color: css('--color-brand-700', '#194b89') } },
        label: { show: true, position: horizontal ? 'right' : 'top', color: ink, fontSize: 12, formatter: (p: { value: unknown }) => (Number(p.value) ? format(Number(p.value)) : '') },
      }],
    });
    const ro = new ResizeObserver(() => chart.resize());
    ro.observe(ref.current);
    return () => { ro.disconnect(); chart.dispose(); };
  }, [data, format, horizontal, table, integer]);

  return (
    <div>
      <div className="mb-2 flex justify-end">
        <button type="button" onClick={() => setTable(!table)} aria-pressed={table} className="rounded-md px-2 py-1 text-sm font-medium text-brand-700 hover:bg-brand-50">
          {table ? 'Show as chart' : 'Show as table'}
        </button>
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
