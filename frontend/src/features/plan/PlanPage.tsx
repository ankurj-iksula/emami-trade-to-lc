// Purpose: the LC plan: the list of planned LCs that the system reads from the Excel file of finance, what the
// newest version changed and the questions it raises, and every version received. A line opens in a drawer, where a
// user changes it or moves it to another trade.
// Roles: Trade, Treasury and Finance change lines. Only Treasury and Finance upload a plan, choose its columns and put
// another version in use.
// Scope: decisions D31, D32, D43. Bank limits are not kept (D40).
import { useMemo, useState, type ReactNode } from 'react';
import { Link, useNavigate } from 'react-router';
import { useAccess, useExportView, useMailbox, useMasters, usePlan, usePlanAction, usePlanColumns, useUpload } from '@/api';
import type { LineState, Masters, Plan, PlanChange, PlanLine, PlanVersion, Tone } from '@/api/types';
import { PageHeader } from '@/components/layout/AppShell';
import { Button } from '@/components/ui/Button';
import { Card, CardFooter, CardHeader } from '@/components/ui/Card';
import { Badge, Callout, Confidence, Empty, ErrorState, PageSkeleton, StateText } from '@/components/ui/display';
import { FileButton } from '@/components/ui/files';
import { Segmented, Select } from '@/components/ui/form';
import { Icon } from '@/components/ui/Icon';
import { ConfirmDialog } from '@/components/ui/overlay';
import { Table, TBody, Td, TFoot, Th, THead, Tr } from '@/components/ui/table';
import { TabPanel, Tabs } from '@/components/ui/Tabs';
import { notify, notifyError } from '@/components/ui/toast';
import { SearchBox, Toolbar, useUrlParam } from '@/features/admin/shared';
import { fmt, plural, when } from '@/lib/format';
import { ColumnChoice } from './ColumnChoice';
import { LineDrawer } from './LineDrawer';
import { bankName, commodityName, LineStateText, lineValue, payText, qtyText, supplierName } from './shared';

const Muted = ({ children }: { children: ReactNode }) => <div className="text-sm font-normal text-ink-500">{children}</div>;

export default function PlanPage() {
  const q = usePlan(); const masters = useMasters(); const nav = useNavigate();
  const { canEdit } = useAccess('lc_plan');
  const canFiles = useAccess('go_ahead').canEdit;
  const exp = useExportView(); const upload = useUpload();
  const [tab, setTab] = useUrlParam('tab', 'lines');
  const [columns, setColumns] = useUrlParam('columns');
  const [sel, setSel] = useUrlParam('line');
  const [group, setGroup] = useUrlParam('group', 'all');
  const [bank, setBank] = useUrlParam('bank', 'all');
  const [text, setText] = useUrlParam('q');
  if (q.isPending || masters.isPending) return <PageSkeleton />;
  if (q.error || masters.error) return <ErrorState error={q.error ?? masters.error} onRetry={() => { void q.refetch(); void masters.refetch(); }} />;
  const p = q.data, m = masters.data;
  const inUse = p.versions.find((v) => v.status === 'inUse');
  const waiting = p.columns ? p.versions.find((v) => v.id === p.columns?.version) : undefined;
  const filters = Object.fromEntries(Object.entries({ group, bank, q: text.trim() }).filter(([, v]) => v && v !== 'all'));
  const exportExcel = () => exp.mutate(['plan', filters], {
    onSuccess: (r) => { window.location.assign(r.url); notify('LC plan exported to Excel', { description: r.fileName }); }, onError: notifyError,
  });
  const send = (f: File) => upload.mutate([f, 'lc_plan'], { onSuccess: () => notify('The LC plan is uploaded', { description: 'The system reads it now. The list changes when it is done.' }), onError: notifyError });
  const uploadButton = canFiles ? <FileButton accept=".xls,.xlsx" busy={upload.isPending} onFile={send}>Upload a plan</FileButton> : null;

  const choosing = !!columns && canFiles;
  const description = inUse
    ? <>Finance sends the plan as an Excel file by email. The system reads it and fills this list. Last read: <strong className="whitespace-nowrap font-semibold text-ink-950">version {inUse.no}</strong>, {when(inUse.receivedAt)}.</>
    : 'Finance sends the plan as an Excel file by email. The system reads it and fills this list.';
  return (
    <>
      <PageHeader title="LC plan" description={description}
        actions={<>{inUse?.mailId && <Button icon="mail" onClick={() => nav(`/mailbox?id=${inUse.mailId}`)}>{byHand(inUse) ? 'Open the file' : 'Open the email'}</Button>}{p.lines.length > 0 && uploadButton}<Button icon="excel" busy={exp.isPending} disabled={!p.lines.length} onClick={exportExcel}>Export to Excel</Button></>} />
      {p.columns && !choosing && (
        <div className="mb-4"><Callout tone="warn" title={`The system cannot read ${waiting ? `version ${waiting.no}` : 'the newest version'} yet`} action={canFiles && <Button size="sm" onClick={() => setColumns(p.columns?.version ?? '')}>Choose the columns</Button>}>
          {!canFiles ? 'Treasury or finance must choose the columns of the Excel file first.' : p.columns.saved ? 'The columns of the Excel file have changed. Show the system which column is which.' : 'Show the system once which column of the Excel file is which.'}{inUse ? ` The list below still shows version ${inUse.no}.` : ''}
        </Callout></div>)}
      {choosing ? <Columns p={p} version={columns} onDone={() => setColumns('')} /> : (
        <>
          {p.openQuestions > 0 && tab !== 'changes' && (
            <div className="mb-4"><Callout tone="warn" title={`${plural(p.openQuestions, 'point')} in version ${inUse?.no ?? ''} ${p.openQuestions === 1 ? 'needs' : 'need'} ${canEdit ? 'your answer' : 'an answer'}`} action={<Button size="sm" onClick={() => setTab('changes')}>{canEdit ? 'Answer now' : 'Open the changes'}</Button>}>All other changes are already in the list.</Callout></div>)}
          <Tabs label="LC plan" value={tab} onChange={setTab} tabs={[{ value: 'lines', label: 'LC lines', count: p.lines.length }, { value: 'changes', label: inUse ? `Changes in version ${inUse.no}` : 'Changes', count: p.changes.length }, { value: 'versions', label: 'All versions', count: p.versions.length }]}>
            <TabPanel value="lines"><Lines p={p} m={m} group={group} setGroup={setGroup} bank={bank} setBank={setBank} q={text} setQ={setText} onOpen={setSel} empty={uploadButton} canEdit={canEdit} /></TabPanel>
            <TabPanel value="changes"><Changes p={p} m={m} inUse={inUse} onOpen={setSel} /></TabPanel>
            <TabPanel value="versions"><Versions waits={p.columns?.version} versions={p.versions} canFiles={canFiles} onColumns={setColumns} /></TabPanel>
          </Tabs>
        </>)}
      {sel && <LineDrawer key={sel} id={sel} onClose={() => setSel('')} />}
    </>
  );
}

/** The column choice of the version that waits for it, or of the version in use, to correct it. */
function Columns({ p, version, onDone }: { p: Plan; version: string; onDone: () => void }) {
  const waits = p.columns?.version === version ? p.columns : null;
  const q = usePlanColumns(version, !waits);
  const c = waits ?? q.data;
  if (!c) return q.error ? <ErrorState error={q.error} onRetry={() => void q.refetch()} /> : <PageSkeleton />;
  return <ColumnChoice key={version} c={c} correct={!waits} onDone={onDone} />;
}

const GROUPS: { key: string; label: string; states: LineState[] }[] = [
  { key: 'free', label: 'Not linked', states: ['free'] }, { key: 'quote', label: 'Quote pending', states: ['missing', 'quote', 'goAhead'] },
  { key: 'ready', label: 'Ready for LC', states: ['ready'] }, { key: 'given', label: 'Given to bank', states: ['given', 'issued'] }, { key: 'cad', label: 'No LC needed', states: ['cad'] },
];
/** A file uploaded by hand has no email; the mailbox still keeps it. */
const byHand = (v: PlanVersion) => !!v.mailId?.startsWith('up-');
const bankKey = (l: PlanLine) => l.bank ?? l.bankText ?? '';

interface LinesProps { p: Plan; m: Masters; group: string; setGroup: (v: string) => void; bank: string; setBank: (v: string) => void; q: string; setQ: (v: string) => void; onOpen: (id: string) => void; empty: ReactNode; canEdit: boolean }
function Lines({ p, m, group, setGroup, bank, setBank, q, setQ, onOpen, empty, canEdit }: LinesProps) {
  const banks = useMemo(() => [...new Map(p.lines.filter(bankKey).map((l) => [bankKey(l), bankName(m, l)])).entries()].sort((a, b) => a[1].localeCompare(b[1])), [p.lines, m]);
  const inGroup = (l: PlanLine) => group === 'all' || !!GROUPS.find((g) => g.key === group)?.states.includes(l.state);
  const needle = q.trim().toLowerCase();
  const rows = p.lines.filter((l) => inGroup(l) && (bank === 'all' || bankKey(l) === bank)
    && (!needle || [l.name, l.tradeName, l.trade, supplierName(m, l), bankName(m, l), l.vessel].join(' ').toLowerCase().includes(needle)));
  const groups = [{ value: 'all', label: 'All', count: p.lines.length }, ...GROUPS.map((g) => ({ value: g.key, label: g.label, count: p.lines.filter((l) => g.states.includes(l.state)).length })).filter((g) => g.count || g.value === group)];
  const sum = (f: (l: PlanLine) => number | null) => rows.reduce((s, l) => s + (f(l) ?? 0), 0);
  // Amounts in different currencies cannot be added up.
  const oneCurrency = new Set(rows.map((l) => l.currency || 'USD')).size <= 1;
  if (!p.lines.length) return <Card><Empty icon="calendar" title={p.columns ? 'The list is still empty' : 'No LC plan yet'} action={p.columns ? undefined : empty}>{p.columns ? 'It fills as soon as the columns of the Excel file are chosen.' : 'The list fills when finance sends the LC plan to the trade mailbox.'}</Empty></Card>;
  return (
    <Card>
      <Toolbar>
        <SearchBox value={q} onChange={setQ} label="Supplier, vessel, bank or trade" />
        <Segmented label="Status" value={group} onChange={setGroup} options={groups} />
        <div className="w-full sm:w-48"><Select label="LC bank" value={bank} onChange={setBank} options={[{ value: 'all', label: 'All banks' }, ...banks.map(([value, label]) => ({ value, label }))]} /></div>
      </Toolbar>
      {!rows.length ? <Empty title="No LC lines match" action={<Button onClick={() => { setQ(''); setGroup('all'); setBank('all'); }}>Show all lines</Button>}>Change the search, the status or the bank.</Empty> : (
        <Table label="LC lines" scroll>
          <THead><Th>LC date</Th><Th>LC bank</Th><Th>Supplier and vessel</Th><Th num>Quantity</Th><Th num>Value</Th><Th>Payment</Th><Th>Trade</Th><Th>Status</Th></THead>
          <TBody>{rows.map((l) => (
            <Tr key={l.id} onClick={() => onOpen(l.id)}>
              <Td label="LC date" className="whitespace-nowrap"><div><button type="button" onClick={(e) => { e.stopPropagation(); onOpen(l.id); }} aria-label={`Open ${l.name}`} className="rounded-sm font-medium text-ink-950 hover:underline">{l.date ? when(l.date) : 'Not known yet'}</button><Muted>{l.name}</Muted></div></Td>
              <Td label="LC bank"><div>{bankName(m, l)}{!l.bank && l.bankText && <div className="text-sm text-warn">Not in the bank master</div>}</div></Td>
              <Td label="Supplier and vessel"><div>{supplierName(m, l)}{!l.supplier && l.supplierText && <div className="text-sm text-warn">Not in the supplier master</div>}<Muted>{l.vessel ?? 'Vessel not known yet'}</Muted></div></Td>
              <Td label="Quantity" num><div>{qtyText(l.qty)}<Muted>{commodityName(m, l)}</Muted></div></Td>
              <Td label="Value" num>{lineValue(l)}</Td>
              <Td label="Payment">{payText(l.payment)}</Td>
              <Td label="Trade">{l.trade ? <strong className="font-medium">{l.tradeName ?? l.trade}</strong> : <span className="whitespace-nowrap text-ink-500">None yet</span>}</Td>
              <Td label="Status" className="md:min-w-36"><div><span className="inline-flex items-center gap-2"><LineStateText line={l} />{l.locked && <Icon name="lock" className="size-4 text-ink-500" />}</span>{l.changedBy && <Muted>Changed by {l.changedBy}</Muted>}</div></Td>
            </Tr>))}</TBody>
          <TFoot><Td colSpan={3}>Total, {plural(rows.length, 'line')}</Td><Td num>{fmt(sum((l) => l.qty))} MT</Td><Td num>{oneCurrency ? lineValue({ value: sum((l) => l.value), currency: rows[0]?.currency ?? 'USD' }) : ''}</Td><Td colSpan={3} className="max-md:hidden!" /></TFoot>
        </Table>)}
      <CardFooter><span className="text-sm text-ink-600">{canEdit ? 'Click a line to change it or to move it to another trade.' : 'Click a line to see its details.'} A line is locked after its LC application is given to the bank.</span></CardFooter>
    </Card>
  );
}

/** The server names a change of the line itself "LC line"; every other change names its value. */
const whole = (c: PlanChange) => c.what === 'LC line' || c.what === 'Whole line';
/** The server sends a quantity or a rate as plain digits, for example 3000. */
const digits = (v: string | null) => (v && /^\d+(\.\d+)?$/.test(v) ? Number(v).toLocaleString('en-US', { maximumFractionDigits: 4 }) : v);
const RESULT: Record<string, string> = { Applied: 'Updated', 'Already so': 'Already the same', Kept: 'Kept as it was', 'New line': 'Added', 'Line removed': 'Removed' };

function Changes({ p, m, inUse, onOpen }: { p: Plan; m: Masters; inUse?: PlanVersion; onOpen: (id: string) => void }) {
  const act = usePlanAction();
  const { canEdit } = useAccess('lc_plan'); const canDate = useAccess('go_ahead').canEdit;
  const thresholds = useMailbox().data?.thresholds;
  const [busy, setBusy] = useState('');
  const before = p.versions.filter((v) => v.status === 'replaced').map((v) => v.no).sort((a, b) => b - a)[0];
  const answer = (c: PlanChange, yes: boolean) => {
    setBusy(`${c.id}:${yes}`);
    act.mutate({ type: 'answerChange', change: c.id, yes }, { onSuccess: (r) => notify(r.message ?? `${c.lineName} is answered.`), onError: notifyError, onSettled: () => setBusy('') });
  };
  if (!p.changes.length) return <Card><Empty icon="check" title={inUse ? `Version ${inUse.no} changed nothing` : 'No changes yet'}>{before ? 'The new version has the same lines as the one before it.' : 'Changes show here when finance sends a second version of the plan.'}</Empty></Card>;
  const rows = [...p.changes].sort((a, b) => Number(!!b.question) - Number(!!a.question));
  return (
    <Card>
      <CardHeader title={before ? `What changed from version ${before} to version ${inUse?.no}` : `What is new in version ${inUse?.no ?? ''}`} meta={inUse?.file ?? undefined} />
      <Table label="Changes in the plan">
        <THead><Th>LC line</Th><Th>What</Th><Th>Before</Th><Th>In the new plan</Th><Th>Result</Th></THead>
        <TBody>{rows.map((c) => {
          const line = p.lines.find((l) => l.id === c.line);
          const dateOnly = (c.key === 'date' || c.what === 'LC date') && !canDate;
          return (
            <Tr key={c.id} tone={c.question ? 'warn' : undefined}>
              <Td label="LC line"><div>{line ? <button type="button" onClick={() => onOpen(c.line)} className="rounded-sm font-medium text-brand-700 hover:underline">{c.lineName}</button> : <strong className="font-medium">{c.lineName}</strong>}<Muted>{line ? `${bankName(m, line, true)}, ${supplierName(m, line, true)}` : c.label}</Muted></div></Td>
              <Td label="What">{whole(c) ? 'Whole line' : c.what}</Td>
              <Td label="Before">{digits(c.from) ?? <span className="text-ink-500">{whole(c) ? (c.to ? 'Not in the plan' : 'In the plan') : 'Empty'}</span>}</Td>
              <Td label="New plan"><span className="inline-flex flex-wrap items-center gap-2"><strong className="font-medium">{whole(c) ? (c.to ? 'In the plan' : 'Not in the plan') : digits(c.to) ?? 'Empty'}</strong>{c.confidence != null && c.question && !whole(c) && thresholds && <Confidence value={c.confidence} thresholds={thresholds} checked={false} />}</span></Td>
              <Td label="Result">{c.question ? (
                <div className="space-y-2">
                  <p>{c.ask}</p>
                  {!canEdit ? <p className="text-sm text-ink-600">Your role can read the plan. Trade, treasury or finance answers this.</p> : dateOnly ? <p className="text-sm text-ink-600">Only finance can answer a question about the LC date.</p> : (
                    <div className="flex flex-wrap gap-2">
                      {c.yes && <Button size="sm" busy={busy === `${c.id}:true`} disabled={act.isPending} onClick={() => answer(c, true)}>{c.yes}</Button>}
                      {c.no && <Button size="sm" busy={busy === `${c.id}:false`} disabled={act.isPending} onClick={() => answer(c, false)}>{c.no}</Button>}
                      {c.question === 'lowConfidence' && line && !line.locked && <Button size="sm" icon="edit" onClick={() => onOpen(c.line)}>Type the value</Button>}
                    </div>)}
                </div>
              ) : <div><StateText tone={c.result === 'Not updated' ? 'warn' : 'ok'}>{RESULT[c.result ?? ''] ?? c.result ?? 'In the list'}</StateText>{c.why && <Muted>{c.why}</Muted>}</div>}</Td>
            </Tr>);
        })}</TBody>
      </Table>
    </Card>
  );
}

const V_STATUS: Record<PlanVersion['status'], [Tone, string]> = { inUse: ['ok', 'In use'], replaced: ['neutral', 'Replaced'], needsColumns: ['warn', 'Columns to choose'], notUsed: ['bad', 'Not used'] };
/** waits: the version that waits for its columns. An older file that still waits has no button: the newer one counts. */
function Versions({ versions, waits, canFiles, onColumns }: { versions: PlanVersion[]; waits?: string; canFiles: boolean; onColumns: (version: string) => void }) {
  const act = usePlanAction();
  const [ask, setAsk] = useState<PlanVersion | null>(null);
  const [open, setOpen] = useState(false);
  const inUse = versions.find((v) => v.status === 'inUse');
  const use = (v: PlanVersion) => act.mutate({ type: 'useVersion', version: v.id }, {
    onSuccess: (p) => { const now = p.versions.find((x) => x.id === v.id); if (now?.status === 'needsColumns') onColumns(v.id); else notify(p.message ?? `The LC plan now uses version ${v.no}.`); },
    onError: notifyError,
  });
  const actions = canFiles && versions.some((v) => v.canUse || v.status === 'inUse' || v.id === waits);
  if (!versions.length) return <Card><Empty icon="history" title="No version yet">Every plan that finance sends is kept here.</Empty></Card>;
  return (
    <Card>
      <Table label="All versions of the plan">
        <THead><Th>Version</Th><Th>File</Th><Th>Sent by</Th><Th>Received</Th><Th num>LC lines</Th><Th>Status</Th>{actions && <Th><span className="sr-only">Actions</span></Th>}</THead>
        <TBody>{versions.map((v) => {
          const [tone, word] = V_STATUS[v.status] ?? ['neutral', 'Received'];
          return (
            <Tr key={v.id}>
              <Td label="Version" strong className="whitespace-nowrap">Version {v.no}</Td>
              <Td label="File" className="min-w-44">{v.mailId ? <Link to={`/mailbox?id=${v.mailId}`} className="wrap-anywhere font-medium text-brand-700 hover:underline">{v.file ?? 'Open the email'}</Link> : <span className="wrap-anywhere">{v.file ?? 'Not recorded'}</span>}</Td>
              <Td label="Sent by">{v.sender ?? 'Not recorded'}</Td><Td label="Received" className="whitespace-nowrap">{when(v.receivedAt)}</Td><Td label="LC lines" num>{v.lines}</Td>
              <Td label="Status"><div><Badge tone={tone}>{word}</Badge>{v.reason && <div className="mt-1 max-w-sm text-sm text-ink-600">{v.reason}</div>}</div></Td>
              {actions && <Td className="text-right">{v.id === waits ? <Button size="sm" variant="primary" onClick={() => onColumns(v.id)}>Choose the columns</Button>
                : v.canUse ? <Button size="sm" aria-label={`Use version ${v.no}`} onClick={() => { setAsk(v); setOpen(true); }}>Use this version</Button>
                  : v.status === 'inUse' && <Button size="sm" onClick={() => onColumns(v.id)}>Check the columns</Button>}</Td>}
            </Tr>);
        })}</TBody>
      </Table>
      <ConfirmDialog open={open} onOpenChange={setOpen} busy={act.isPending} onConfirm={() => { setOpen(false); if (ask) use(ask); }}
        opts={ask && { title: `Use version ${ask.no} of the plan?`, confirm: 'Use this version', icon: 'check',
          body: `${ask.sender ? `It was sent by ${ask.sender}. ` : ''}The system reads the file and changes the LC lines${inUse ? ` from version ${inUse.no}` : ''}. Lines that are already with the bank do not change. The tab Changes shows every difference.` }} />
    </Card>
  );
}
