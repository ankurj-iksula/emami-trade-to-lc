// Purpose: the documents of one LC draft: exactly the issuing bank's template set (S5-D09), plus the
// insurance policy copy and the stamp paper item. Each shows its state (ready, missing, arranged by
// hand) and opens as PDF or downloads as Word or PDF (S5-W16). A document whose PDF
// was not made says so, because the pack cannot be submitted without it. The covering letter lists its
// enclosures (S5-D06). A draft not yet submitted can be generated again with the bank's current
// templates after the admin loads a new one (Q-S5-A05-1).
import { docNote, TEMPLATE_KIND } from '@/api/rules/lc';
import type { Pack, PackDoc } from '@/api/types';
import { Button } from '@/components/ui/Button';
import { Card, CardHeader } from '@/components/ui/Card';
import { Badge, Empty } from '@/components/ui/display';
import { OpenFile } from '@/components/ui/files';
import { Icon } from '@/components/ui/Icon';
import { plural, when } from '@/lib/format';
import { useLookups, useWork } from '../context';

const STATE = { ready: { tone: 'ok', label: 'Ready' }, missing: { tone: 'bad', label: 'Missing' }, byHand: { tone: 'neutral', label: 'Arranged by hand' } } as const;

function DocRow({ doc, bankShort, made }: { doc: PackDoc; bankShort: string; made: boolean }) {
  const s = STATE[doc.state];
  // Before the documents are made, every template document is open. That is no error, so it gets no red mark.
  const notYet = !made && !!doc.templateId;
  return (
    <li className="border-b border-line px-5 py-3 last:border-b-0">
      <div className="flex flex-wrap items-start gap-x-3 gap-y-2">
        <Icon name="file" className="mt-0.5 text-ink-500" />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2"><span className="text-base font-medium">{doc.name}</span>{doc.pdfMissing ? <Badge tone="bad" icon="alert">PDF not made</Badge> : notYet ? null : doc.state === 'ready' ? <span className="text-sm text-ink-500">{s.label}</span> : <Badge tone={s.tone}>{s.label}</Badge>}</div>
          <div className="text-sm text-ink-600">{doc.templateId ? `${TEMPLATE_KIND[doc.kind]}. ` : ''}{doc.pdfMissing ? 'The Word file was made, but its PDF was not. Make the documents again. They cannot go to the bank without the PDF.' : docNote(doc, bankShort, made)}</div>
          {doc.enclosures && (
            <div className="mt-2 text-sm">
              <div className="font-medium text-ink-800">Enclosures listed in the letter ({doc.enclosures.length})</div>
              <ol className="mt-1 list-decimal space-y-0.5 pl-5 text-ink-600">{doc.enclosures.map((e) => <li key={e}>{e}</li>)}</ol>
            </div>
          )}
        </div>
        <div className="flex flex-wrap gap-2 max-md:basis-full max-md:pl-7">
          <OpenFile id={doc.pdfFileId} label="Open PDF" size="sm" variant="ghost" />
          <OpenFile id={doc.wordFileId} label="Download Word" size="sm" />
          {doc.templateId && <OpenFile id={doc.pdfFileId} label="Download PDF" size="sm" />}
        </div>
      </div>
    </li>
  );
}

export function DocumentsTab({ pack, editable }: { pack: Pack; editable: boolean }) {
  const { act, busy } = useWork();
  const b = useLookups().bank(pack.bank);
  const templates = pack.docs.filter((d) => d.templateId).length;
  const made = !!pack.generatedAt;
  const ready = pack.docs.filter((d) => d.state === 'ready' && !d.pdfMissing).length;
  return (
    <Card>
      <CardHeader level={3} title={`${b?.short ?? 'Bank'} document set`}
        meta={`${ready} of ${plural(pack.docs.length, 'document')} ready. ${made ? `${plural(templates, 'template')} filled, last on ${when(pack.generatedAt)}.` : 'The documents are not made yet.'}`}
        actions={editable ? <Button size="sm" disabled={pack.blocks.length > 0} title={pack.blocks.length ? pack.blocks.join(' ') : undefined} icon={made ? 'refresh' : 'file'} variant={made ? 'secondary' : 'primary'} busy={busy} onClick={() => act({ type: 'generatePack', line: pack.line }, made ? 'The documents are made again' : 'The documents are made', { description: "The bank's current templates are used." })}>{made ? 'Make them again' : 'Make documents'}</Button> : undefined} />
      {pack.docs.length === 0
        ? <Empty icon="file" title="No documents yet">This bank has no document templates yet. An administrator adds them on the Banks and templates page.</Empty>
        : <ul>{pack.docs.map((d) => <DocRow key={d.templateId ?? d.name} doc={d} bankShort={b?.short ?? 'The bank'} made={made} />)}</ul>}
      <p className="border-t border-line px-5 py-3 text-sm text-ink-500">Documents are produced unsigned, for signature by hand.{pack.docs.some((d) => d.wordFileId && d.pdfFileId) && ' Word and PDF copies carry the same values.'}</p>
    </Card>
  );
}
