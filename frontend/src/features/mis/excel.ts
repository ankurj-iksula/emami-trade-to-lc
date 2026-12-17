// Purpose: one-click Excel export of the view on screen (S6-A06, S4-D01). The server writes the file
// with exactly the rows and columns of the view for the filters given; the browser downloads it.
// Used by the MIS page, the audit log and the step 4 allocation. No PDF export exists anywhere.
import { API_MODE, useExportView } from '@/api';
import type { ExportView } from '@/api/types';
import { notify, notifyError } from '@/components/ui/toast';

function download(url: string, fileName: string) {
  const a = Object.assign(document.createElement('a'), { href: url, download: fileName });
  document.body.appendChild(a); a.click(); a.remove();
}

/** Returns run(view, filters) and which view is being exported now. */
export function useExcelExport() {
  const ex = useExportView();
  const run = (view: ExportView, filters: Record<string, string>, rows?: number) => ex.mutate([view, filters], {
    onSuccess: (f) => {
      if (API_MODE === 'live') download(f.url, f.fileName);
      notify('Excel file ready', { description: rows != null ? `${f.fileName}, ${rows} ${rows === 1 ? 'row' : 'rows'}` : f.fileName });
    },
    onError: notifyError,
  });
  return { run, busyView: ex.isPending ? ex.variables?.[0] : undefined };
}

/** Drops empty values so the export and the URL carry only the filters in use. */
export const activeFilters = (f: Record<string, string | undefined>) =>
  Object.fromEntries(Object.entries(f).filter(([, v]) => v != null && v !== '' && v !== 'all')) as Record<string, string>;
