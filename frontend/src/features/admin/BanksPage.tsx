// Purpose: bank master: SWIFT code, branch, contact email, role, the RFQ email template and the
// bank's own LC document templates (up to 12 Word templates, each with a type; P-M14, S5-D09).
// LC drafts use exactly the issuing bank's templates; a bank with none gets no draft (Q-S5-A04-1).
// Replacing a template keeps the earlier file (Q-S5-A05-1). The LC limit is information only and
// is never checked.
// Scope: list, search, filter by role, add and edit; templates are managed in their own drawer.
import { useState } from 'react';
import { useAccess, useMasters, useRemoveBankTemplate, useTemplates, useUploadBankTemplate } from '@/api';
import { MAX_TEMPLATES, TEMPLATE_KIND } from '@/api/rules/lc';
import type { Bank, BankTemplate, TemplateKind } from '@/api/types';
import { Button } from '@/components/ui/Button';
import { Fact } from '@/components/ui/Card';
import { Badge, Callout, Mono } from '@/components/ui/display';
import { FileButton } from '@/components/ui/files';
import { Field, Input, Segmented, Select } from '@/components/ui/form';
import { ConfirmDialog, Drawer, type ConfirmOptions } from '@/components/ui/overlay';
import { notify, notifyError } from '@/components/ui/toast';
import { NR, bankLimit, show, when } from '@/lib/format';
import { MasterTable } from './MasterTable';
import { useUrlParam } from './shared';

const KINDS = (Object.keys(TEMPLATE_KIND) as TemplateKind[]).map((k) => ({ value: k, label: TEMPLATE_KIND[k] }));

function TemplateRow({ bank, t, canEdit, onRemove }: { bank: Bank; t: BankTemplate; canEdit: boolean; onRemove: (t: BankTemplate) => void }) {
  const up = useUploadBankTemplate();
  return (
    <li className="flex flex-wrap items-start gap-x-3 gap-y-2 border-b border-line py-3 last:border-b-0">
      <div className="min-w-0 flex-1">
        <div className="text-base font-medium">{t.name}</div>
        <div className="text-sm text-ink-600">{TEMPLATE_KIND[t.kind]}. <Mono>{t.fileName}</Mono>{t.updatedAt ? <>, loaded {when(t.updatedAt)}</> : null}.</div>
      </div>
      {canEdit && (
        <div className="flex flex-wrap gap-1.5">
          <FileButton size="sm" accept=".docx" busy={up.isPending}
            onFile={(f) => up.mutate([bank.id, f, t.kind, t.name, t.id], { onSuccess: () => notify(`${t.name} replaced`, { description: 'The earlier file is kept. New LC drafts use the new template.' }), onError: notifyError })}>Replace</FileButton>
          <Button size="sm" variant="danger" onClick={() => onRemove(t)}>Remove</Button>
        </div>
      )}
    </li>
  );
}

function TemplatesDrawer({ bankId, onClose }: { bankId: string; onClose: () => void }) {
  const [open, setOpen] = useState(true);
  const bank = useMasters().data?.banks.find((b) => b.id === bankId);
  const { canEdit } = useAccess('admin');
  const up = useUploadBankTemplate();
  const rm = useRemoveBankTemplate();
  const [name, setName] = useState('');
  const [kind, setKind] = useState('');
  const [tried, setTried] = useState(false);
  const [confirm, setConfirm] = useState<{ o: ConfirmOptions; t: BankTemplate } | null>(null);
  if (!bank) return null;
  const full = bank.templates.length >= MAX_TEMPLATES;
  const nameErr = tried && !name.trim() ? 'Enter the name of the document.' : undefined;
  const kindErr = tried && !kind ? 'Choose the type of document.' : undefined;
  const add = (f: File) => {
    setTried(true);
    if (!name.trim() || !kind) return;
    up.mutate([bank.id, f, kind, name.trim()], {
      onSuccess: () => { notify(`${name.trim()} added to ${bank.short}`, { description: 'New LC drafts for this bank include it.' }); setName(''); setKind(''); setTried(false); },
      onError: notifyError,
    });
  };
  return (
    <Drawer open={open} onOpenChange={(o) => { setOpen(o); if (!o) setTimeout(onClose, 300); }} title={`${bank.short} document templates`}
      description={`${bank.templates.length} of ${MAX_TEMPLATES} templates. Each LC draft for ${bank.name} is filled from exactly these Word templates.`}>
      <div className="space-y-5">
        {bank.templates.length === 0
          ? <Callout tone="warn" title="No templates loaded">No LC draft can be made for this bank until its document templates are loaded. Another bank's templates are never used.</Callout>
          : <ul>{bank.templates.map((t) => <TemplateRow key={t.id} bank={bank} t={t} canEdit={canEdit} onRemove={(x) => setConfirm({ t: x, o: { title: `Remove "${x.name}"?`, body: 'New LC drafts for this bank will not include this document. Drafts already made keep their documents, and the file is kept.', confirm: 'Remove template', danger: true } })} />)}</ul>}
        {!bank.templates.some((t) => t.kind === 'stamp') && bank.templates.length > 0 && <p className="text-sm text-ink-600">This bank has no stamp paper template, so each LC pack lists the stamp paper as an item the user arranges by hand.</p>}
        {canEdit && (
          <div className="rounded-lg border border-line bg-surface-2 p-4">
            <h3 className="text-md font-semibold">Add a template</h3>
            {full ? <p className="mt-1 text-base text-ink-600">This bank has {MAX_TEMPLATES} templates, the most a bank can have. Replace or remove one first.</p> : (
              <div className="mt-3 grid gap-3 sm:grid-cols-2">
                <Field label="Document name" error={nameErr}>{(id, d) => <Input id={id} aria-describedby={d} invalid={!!nameErr} value={name} onChange={(e) => setName(e.target.value)} />}</Field>
                <Field label="Type of document" error={kindErr}>{(id) => <Select id={id} label="Type of document" placeholder="Choose a type" value={kind} onChange={setKind} options={KINDS} />}</Field>
                <div className="sm:col-span-2"><FileButton accept=".docx" busy={up.isPending} onFile={add}>Upload Word template</FileButton><p className="mt-1.5 text-sm text-ink-500">A Word file (.docx) with the bank's own layout.</p></div>
              </div>
            )}
          </div>
        )}
        <p className="text-sm text-ink-500">When a template is replaced or removed, the earlier file is kept. Drafts already made keep the template they were made with.</p>
      </div>
      <ConfirmDialog open={!!confirm} onOpenChange={(o) => { if (!o) setConfirm(null); }} opts={confirm?.o ?? null} busy={rm.isPending}
        onConfirm={() => { const t = confirm!.t; setConfirm(null); rm.mutate([bank.id, t.id], { onSuccess: () => notify(`${t.name} removed`, { description: 'The file is kept for the record.' }), onError: notifyError }); }} />
    </Drawer>
  );
}

export default function BanksPage() {
  const [role, setRole] = useUrlParam('role', 'all');
  const [tpl, setTpl] = useState<string | null>(null);
  const templates = useTemplates().data ?? [];
  const tplName = (id: string | null) => templates.find((x) => x.id === id)?.name ?? null;
  return (
    <>
      <MasterTable<Bank>
        kind="banks" title="Banks" noun="bank"
        description="Issuing, reimbursing and confirming banks with their SWIFT code, contact email, RFQ email template and LC document templates. LC limits are shown as information only."
        rowKey={(r) => r.id} rowLabel={(r) => r.name} searchText={(r) => `${r.name} ${r.short} ${r.swift} ${r.branch ?? ''}`}
        blank={() => ({ id: '', name: '', short: '', swift: '', branch: '', email: '', role: 'Issuing', rfqTemplateId: '', templates: [], limitM: null, usedM: null })}
        rowTone={(r) => (r.role === 'Issuing' && (!r.templates.length || !r.rfqTemplateId) ? 'warn' : undefined)}
        filter={(m) => ({
          control: <Segmented label="Bank role" value={role} onChange={setRole} options={[
            { value: 'all', label: 'All', count: m.banks.length },
            ...(['Issuing', 'Reimbursing', 'Confirming'] as const).map((x) => ({ value: x, label: x, count: m.banks.filter((b) => b.role === x).length }))]} />,
          test: (r) => role === 'all' || r.role === role,
        })}
        columns={[
          { key: 'name', label: 'Bank', render: (r) => <span>{r.name}<span className="block text-sm font-normal text-ink-500">{show(r.branch)}</span></span>, sort: (r) => r.name },
          { key: 'swift', label: 'SWIFT', render: (r) => <Mono>{show(r.swift)}</Mono>, sort: (r) => r.swift, hideSm: true },
          { key: 'role', label: 'Role', render: (r) => r.role, sort: (r) => r.role },
          { key: 'templates', label: 'Document templates', sort: (r) => r.templates.length, render: (r) => (
            <button type="button" onClick={(e) => { e.stopPropagation(); setTpl(r.id); }} aria-label={`Document templates of ${r.name}`}
              className="rounded-md text-left text-sm font-medium text-brand-700 underline decoration-brand-300 underline-offset-[3px] hover:text-brand-800">
              {r.templates.length ? `${r.templates.length} of ${MAX_TEMPLATES}` : 'None, add templates'}
            </button>) },
          { key: 'rfq', label: 'RFQ email template', render: (r) => (r.rfqTemplateId ? <Badge tone="ok">{tplName(r.rfqTemplateId) ?? 'Set'}</Badge> : <Badge tone="warn">Not set</Badge>), sort: (r) => (r.rfqTemplateId ? 1 : 0), hideSm: true },
          { key: 'limit', label: 'LC limit (information)', hideSm: true, render: (r) => { const l = bankLimit(r); return l ? <span className="num text-sm">USD {l.used.toFixed(1)}M used of {l.limit}M</span> : <span className="text-ink-500">{NR}</span>; }, sort: (r) => r.limitM },
        ]}
        detail={(r) => (
          <div className="space-y-3">
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
              <Fact label="Document templates" flag={!r.templates.length}>{r.templates.length ? `${r.templates.length} of ${MAX_TEMPLATES}` : 'None loaded'}</Fact>
              <Fact label="RFQ email template" flag={!r.rfqTemplateId}>{r.rfqTemplateId ? tplName(r.rfqTemplateId) ?? 'Set' : 'Not set'}</Fact>
              <Fact label="LC limit (information only)">{show(bankLimit(r), (l) => `USD ${l.used.toFixed(1)}M of ${l.limit}M`)}</Fact>
            </div>
            <p className="text-sm text-ink-600">Manage the Word templates with the link in the Document templates column of the list.</p>
          </div>
        )}
        fields={() => [
          { key: 'id', label: 'System code', required: true, validate: (v) => (/^[a-z0-9-]+$/.test(String(v ?? '')) ? undefined : 'Use lower-case letters, digits and dashes only.') },
          { key: 'short', label: 'Short name', required: true },
          { key: 'name', label: 'Bank name', required: true, wide: true },
          { key: 'swift', label: 'SWIFT code', required: true, validate: (v) => (/^[A-Z0-9]{8}([A-Z0-9]{3})?$/.test(String(v ?? '').trim()) ? undefined : 'A SWIFT code has 8 or 11 capital letters and digits.') },
          { key: 'email', label: 'Trade desk email', required: true, hint: 'The RFQ and the LC pack are sent to this address.', validate: (v) => (/^\S+@\S+\.\S+$/.test(String(v ?? '').trim()) ? undefined : 'Please enter a valid email address.') },
          { key: 'branch', label: 'Branch', wide: true },
          { key: 'role', label: 'Role', kind: 'select', options: ['Issuing', 'Reimbursing', 'Confirming'].map((x) => ({ value: x, label: x })) },
          { key: 'rfqTemplateId', label: 'RFQ email template', kind: 'select', hint: 'No RFQ can be sent to this bank until a template is set.',
            options: [{ value: '', label: 'Not set' }, ...templates.map((x) => ({ value: x.id, label: x.name }))] },
          { key: 'limitM', label: 'LC limit in USD million', kind: 'number', min: 0, max: 10000, hint: 'Information only. It is never checked.' },
          { key: 'usedM', label: 'Limit used in USD million', kind: 'number', readOnly: true, hint: 'Information only.' },
        ]}
      />
      {tpl && <TemplatesDrawer key={tpl} bankId={tpl} onClose={() => setTpl(null)} />}
    </>
  );
}
