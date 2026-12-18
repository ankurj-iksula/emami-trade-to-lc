// Purpose: shared controls for files: pick a file to upload, and open a stored file.
// Stored files open at /api/files/{id} in a new tab.
import { useRef, type ReactNode } from 'react';
import { fileUrl } from '@/api';
import { Button } from './Button';

/** A button that opens the file picker and hands the chosen file to onFile. An empty accept allows any file. */
export function FileButton({ onFile, accept = '.pdf,.docx,.png,.jpg,.jpeg', children, variant = 'secondary', busy, disabled, size }: {
  onFile: (f: File) => void; accept?: string; children: ReactNode; variant?: 'primary' | 'secondary' | 'ghost'; busy?: boolean; disabled?: boolean; size?: 'sm' | 'md';
}) {
  const ref = useRef<HTMLInputElement>(null);
  return (
    <>
      <input ref={ref} type="file" accept={accept} className="sr-only" tabIndex={-1} aria-hidden
        onChange={(e) => { const f = e.target.files?.[0]; if (f) onFile(f); e.target.value = ''; }} />
      <Button variant={variant} size={size} busy={busy} disabled={disabled} icon="upload" onClick={() => ref.current?.click()}>{children}</Button>
    </>
  );
}

/** Opens a stored file in a new tab. label is the visible text, for example "Open original TC (PDF)". */
export function OpenFile({ id, label, variant = 'secondary', size }: { id: string | null | undefined; label: string; variant?: 'primary' | 'secondary' | 'ghost'; size?: 'sm' | 'md' }) {
  if (!id) return null;
  return (
    <Button variant={variant} size={size} onClick={() => window.open(fileUrl(id), '_blank', 'noopener')} icon="file">{label}</Button>
  );
}
