// Purpose: the admin landing page. It leads with what needs an admin's attention (bank forms
// awaited, draft suppliers, rules switched off, mailbox), then links to every admin area with its
// size, then the latest changes from the audit log.
// Inputs: masters, rules, users, mailbox and audit. Output: links only; nothing is changed here.
import { Link } from 'react-router';
import { useAudit, useLists, useMailbox, useMasters, useRules, useUsers } from '@/api';
import { Card, CardHeader } from '@/components/ui/Card';
import { ErrorState, PageSkeleton } from '@/components/ui/display';
import { Icon, type IconName } from '@/components/ui/Icon';
import { PageHeader } from '@/components/layout/AppShell';
import { plural } from '@/lib/format';

interface Area { to: string; icon: IconName; title: string; size?: string; about: string }
interface Attention { to: string; tone: 'warn' | 'bad' | 'info'; title: string; detail: string }

function AreaLink({ a }: { a: Area }) {
  return (
    <Link to={a.to} className="group flex gap-3 rounded-lg border border-line bg-surface p-4 transition-colors hover:border-brand-300 hover:bg-brand-50/40 focus-visible:outline-2 focus-visible:outline-brand-500">
      <span className="grid size-9 shrink-0 place-items-center rounded-md bg-surface-3 text-ink-600 group-hover:bg-brand-100 group-hover:text-brand-700"><Icon name={a.icon} /></span>
      <span className="min-w-0 flex-1">
        <span className="flex items-baseline gap-2"><span className="text-md font-semibold text-ink-950">{a.title}</span>{a.size && <span className="num text-sm text-ink-500">{a.size}</span>}</span>
        <span className="mt-0.5 block text-sm text-ink-600">{a.about}</span>
      </span>
      <Icon name="chevron" className="mt-2 size-4 shrink-0 text-ink-400 transition-transform group-hover:translate-x-0.5 group-hover:text-brand-600" />
    </Link>
  );
}

function Group({ title, areas }: { title: string; areas: Area[] }) {
  return (
    <section aria-labelledby={'g-' + title} className="mt-8">
      <h2 id={'g-' + title} className="mb-3 text-lg font-semibold">{title}</h2>
      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">{areas.map((a) => <AreaLink key={a.to} a={a} />)}</div>
    </section>
  );
}

export default function AdminOverview() {
  const m = useMasters(); const rules = useRules(); const lists = useLists(); const users = useUsers(); const mb = useMailbox(); const audit = useAudit();
  if (m.isPending) return <PageSkeleton />;
  if (m.error) return <ErrorState error={m.error} onRetry={() => m.refetch()} />;
  const d = m.data;

  const issuing = d.banks.filter((b) => b.role === 'Issuing');
  const noTemplates = issuing.filter((b) => b.templates.length === 0);
  const noRfq = issuing.filter((b) => !b.rfqTemplateId || !b.email);
  const noClauses = d.suppliers.filter((s) => s.status === 'Active' && s.clauses.length === 0);
  const draftSuppliers = d.suppliers.filter((s) => s.status === 'Draft');
  const rulesOff = rules.data?.filter((r) => !r.on) ?? [];
  const emptyLists = lists.data ? [lists.data.classSocieties.length ? null : 'approved class societies', lists.data.oglStatuses.length ? null : 'OGL statuses'].filter(Boolean) as string[] : [];
  const noLimit = rules.data?.filter((r) => r.on && r.limit === null) ?? [];
  const attention: Attention[] = [
    ...(mb.data && !mb.data.connected ? [{ to: '/admin/mailbox', tone: 'bad' as const, title: 'The mailbox is not connected', detail: 'No new emails are being read. Ask IT to check the Microsoft 365 connection.' }] : []),
    ...(noTemplates.length ? [{ to: '/admin/banks', tone: 'warn' as const, title: `${plural(noTemplates.length, 'issuing bank')} with no LC document templates`, detail: noTemplates.map((b) => b.short).join(', ') + '. LC drafts cannot be made for these banks until their Word templates are loaded.' }] : []),
    ...(noRfq.length ? [{ to: '/admin/banks', tone: 'warn' as const, title: `${plural(noRfq.length, 'issuing bank')} with no RFQ template or contact email`, detail: noRfq.map((b) => b.short).join(', ') + '. An RFQ cannot be sent to these banks.' }] : []),
    ...(noClauses.length ? [{ to: '/admin/suppliers', tone: 'warn' as const, title: `${plural(noClauses.length, 'active supplier')} with no standard clauses`, detail: noClauses.map((s) => s.short).join(', ') + '. LC drafts cannot be made for these suppliers until the clauses are added.' }] : []),
    ...(draftSuppliers.length ? [{ to: '/admin/suppliers?status=Draft', tone: 'warn' as const, title: `${plural(draftSuppliers.length, 'supplier')} in draft`, detail: draftSuppliers.map((s) => s.short).join(', ') + '. Draft suppliers cannot be used on a new trade.' }] : []),
    ...(emptyLists.length ? [{ to: emptyLists.includes('OGL statuses') && emptyLists.length === 1 ? '/admin/templates' : '/admin/rules', tone: 'info' as const, title: `The list of ${emptyLists.join(' and the list of ')} is empty`, detail: 'While a list is empty, users check that value by hand or type it.' }] : []),
    ...(noLimit.length ? [{ to: '/admin/rules', tone: 'info' as const, title: `${plural(noLimit.length, 'vessel check')} with no limit set`, detail: noLimit.map((r) => r.name).join(', ') + '. Until a limit is set, users check these by hand.' }] : []),
    ...(rulesOff.length ? [{ to: '/admin/rules', tone: 'warn' as const, title: `${plural(rulesOff.length, 'vessel check')} switched off`, detail: rulesOff.map((r) => r.name).join(', ') + '. Vessels are not checked against these.' }] : []),
  ];

  const masters: Area[] = [
    { to: '/admin/suppliers', icon: 'users', title: 'Suppliers', size: String(d.suppliers.length), about: 'LC type, issuing banks and standard clauses.' },
    { to: '/admin/banks', icon: 'bank', title: 'Banks', size: String(d.banks.length), about: 'SWIFT, contact email, RFQ template and the LC document templates.' },
    { to: '/admin/vessels', icon: 'ship', title: 'Vessels', size: String(d.vessels.length), about: 'Particulars from Q88 used in the vessel check.' },
    { to: '/admin/commodities', icon: 'box', title: 'Commodities', size: String(d.commodities.length), about: 'HS codes and quality standards.' },
    { to: '/admin/ports', icon: 'anchor', title: 'Ports', size: String(d.ports.length), about: 'Load and discharge ports.' },
  ];
  const setup: Area[] = [
    { to: '/admin/rules', icon: 'shield', title: 'Vessel checks', size: rules.data ? `${rules.data.length - rulesOff.length} of ${rules.data.length} on` : undefined, about: 'IMO number, capacity, insurance and class, and the approved class societies.' },
    { to: '/admin/templates', icon: 'template', title: 'Email templates', about: 'RFQ and LC pack emails sent to banks, and the OGL statuses.' },
    { to: '/admin/mailbox', icon: 'mail', title: 'Mailbox and reading', size: mb.data ? `${mb.data.thresholds.medium}% / ${mb.data.thresholds.high}%` : undefined, about: 'Mailbox connection and confidence thresholds.' },
  ];
  const access: Area[] = [
    { to: '/admin/users', icon: 'lock', title: 'Users and access', size: users.data ? String(users.data.filter((u) => u.active).length) + ' active' : undefined, about: 'Who can sign in and what each role can do.' },
    { to: '/admin/audit', icon: 'history', title: 'Audit log', about: 'Every change, with who made it and when.' },
  ];

  return (
    <>
      <PageHeader title="Admin" description="Masters, rules, templates and access. Changes here apply to every trade and are recorded in the audit log." />
      <Card>
        <CardHeader title="Needs attention" meta={attention.length ? plural(attention.length, 'item') : undefined} />
        {attention.length === 0 ? (
          <p className="flex items-center gap-2 px-5 py-4 text-base text-ink-600"><Icon name="check" className="text-ok" />Nothing needs an admin right now.</p>
        ) : (
          <ul className="divide-y divide-line">
            {attention.map((a) => (
              <li key={a.title}>
                <Link to={a.to} className="flex items-start gap-3 px-5 py-3.5 hover:bg-surface-2 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-brand-500">
                  <Icon name={a.tone === 'info' ? 'info' : 'alert'} className={a.tone === 'bad' ? 'mt-0.5 text-bad' : a.tone === 'info' ? 'mt-0.5 text-info' : 'mt-0.5 text-warn'} />
                  <span className="min-w-0 flex-1"><span className="block font-medium text-ink-950">{a.title}</span><span className="block text-sm text-ink-600">{a.detail}</span></span>
                  <span className="shrink-0 text-sm font-medium text-brand-700">Open</span>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </Card>
      <Group title="Masters" areas={masters} />
      <Group title="Rules and messages" areas={setup} />
      <Group title="Access and records" areas={access} />
      {audit.data && audit.data.length > 0 && (
        <Card className="mt-8">
          <CardHeader title="Latest changes" actions={<Link to="/admin/audit" className="text-sm font-medium text-brand-700 hover:underline">Open the audit log</Link>} />
          <ul className="divide-y divide-line">
            {audit.data.slice(0, 5).map((e, i) => (
              <li key={i} className="grid gap-1 px-5 py-3 sm:grid-cols-[11rem_1fr] sm:gap-4">
                <span className="num text-sm text-ink-500">{e.t}</span>
                <span className="text-base"><span className="font-medium">{e.who}</span><span className="text-ink-600">: {e.what}</span></span>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </>
  );
}
