// Purpose: the admin landing page. It leads with what needs an admin's attention (bank forms
// awaited, draft suppliers, mailbox), then links to every admin area with its
// size, then the latest changes from the audit log.
// Inputs: masters, lists, users, mailbox and audit. Output: links only; nothing is changed here.
import { Link } from 'react-router';
import { useAudit, useCompany, useLists, useMailbox, useMasters, useUsers } from '@/api';
import { Card, CardHeader } from '@/components/ui/Card';
import { ErrorState, PageSkeleton } from '@/components/ui/display';
import { Icon, type IconName } from '@/components/ui/Icon';
import { PageHeader } from '@/components/layout/AppShell';
import { hasDocuments } from '@/api/rules/lc';
import { plural, when } from '@/lib/format';
import { AdminGate } from './shared';

interface Area { to: string; icon: IconName; title: string; size?: string; about: string }
interface Attention { to: string; tone: 'warn' | 'bad' | 'info'; title: string; detail: string }

function AreaRow({ a }: { a: Area }) {
  return (
    <li>
      <Link to={a.to} className="group flex items-center gap-4 px-5 py-3 transition-colors hover:bg-surface-2 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-brand-500">
        <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-surface-3 text-ink-600 group-hover:text-brand-700"><Icon name={a.icon} /></span>
        <span className="min-w-0 flex-1">
          <span className="flex items-baseline gap-2"><span className="text-base font-medium text-ink-950">{a.title}</span>{a.size && <span className="num text-sm text-ink-500">{a.size}</span>}</span>
          <span className="block text-sm text-ink-600">{a.about}</span>
        </span>
        <Icon name="chevron" className="size-4 shrink-0 text-ink-400 group-hover:text-brand-600" />
      </Link>
    </li>
  );
}

/** One admin section: a heading and one card with a divided list, the same pattern as "Needs attention". */
function Group({ title, areas }: { title: string; areas: Area[] }) {
  const id = 'g-' + title.toLowerCase().replace(/[^a-z]+/g, '-');
  return (
    <section aria-labelledby={id}>
      <h2 id={id} className="mb-3 text-lg font-semibold">{title}</h2>
      <Card><ul className="divide-y divide-line">{areas.map((a) => <AreaRow key={a.to} a={a} />)}</ul></Card>
    </section>
  );
}

export default function AdminOverview() {
  return <AdminGate title="Admin"><AdminOverviewBody /></AdminGate>;
}

function AdminOverviewBody() {
  const m = useMasters(); const lists = useLists(); const users = useUsers(); const mb = useMailbox(); const audit = useAudit(); const company = useCompany();
  if (m.isPending) return <PageSkeleton />;
  if (m.error) return <ErrorState error={m.error} onRetry={() => m.refetch()} />;
  const d = m.data;

  const issuing = d.banks.filter((b) => b.role === 'Issuing');
  const noTemplates = issuing.filter((b) => b.templates.length === 0);
  const noRfq = issuing.filter((b) => !b.email || (company.data?.askBanks !== false && !b.rfqTemplateId));
  const noDocuments = d.suppliers.filter((s) => s.status === 'Active' && !hasDocuments(s));
  // Banks whose templates are loaded but whose wording for fields 48, 71B or 78 is missing.
  const noText = issuing.filter((b) => b.templates.length > 0 && !(b.bankText?.presentation?.trim() && b.bankText?.charges?.trim() && b.bankText?.instructions?.trim()));
  const draftSuppliers = d.suppliers.filter((s) => s.status === 'Draft');
  const emptyLists = lists.data ? [lists.data.classSocieties.length ? null : 'approved class societies', lists.data.oglStatuses.length ? null : 'OGL statuses'].filter(Boolean) as string[] : [];
  const missing = [[d.banks, 'banks', 'An LC line needs its bank from this list.'], [d.suppliers, 'suppliers', 'An LC draft needs the supplier of the trade and its documents required (46A).'], [d.commodities, 'commodities', 'A trade confirmation can be confirmed only after the user chooses a commodity from this list.'], [d.ports, 'ports', 'In step 3 the discharge port of a vessel is matched to this list.']] as const;
  const attention: Attention[] = [
    ...missing.filter(([list]) => !list.length).map(([, name, why]) => ({ to: `/admin/${name}`, tone: 'warn' as const, title: `No ${name} yet`, detail: `${why} Open the list to add them.` })),
    ...(company.data && !company.data.applicant.trim() ? [{ to: '/admin/templates', tone: 'warn' as const, title: 'The LC applicant is not set', detail: 'Field 50 is empty on every LC draft, and a draft cannot be submitted without it. Fill it in the company settings.' }] : []),
    ...(company.data && !company.data.financeEmail.trim() ? [{ to: '/admin/templates', tone: 'warn' as const, title: 'The email address of finance is not set', detail: 'No request for a quote or for the go-ahead can go to finance without it. Fill it in the company settings.' }] : []),
    ...(mb.data && (!mb.data.address || !mb.data.connected) ? [{ to: '/admin/mailbox', tone: 'bad' as const, title: mb.data.address ? 'The mailbox is not connected' : 'No mailbox connected', detail: 'No new emails are being read. Ask IT to check the Microsoft 365 connection.' }] : []),
    ...(noTemplates.length ? [{ to: '/admin/banks', tone: 'warn' as const, title: `${plural(noTemplates.length, 'issuing bank')} with no LC document templates`, detail: noTemplates.map((b) => b.short).join(', ') + '. LC drafts cannot be made for these banks until their Word templates are loaded.' }] : []),
    ...(noText.length ? [{ to: '/admin/banks', tone: 'warn' as const, title: `${plural(noText.length, 'issuing bank')} with LC field texts missing`, detail: noText.map((b) => b.short).join(', ') + '. Fields 48, 71B or 78 show as to fill on every LC draft for these banks until the text is added.' }] : []),
    ...(noRfq.length ? [{ to: '/admin/banks', tone: 'warn' as const, title: `${plural(noRfq.length, 'issuing bank')} with no contact email or quote request template`, detail: noRfq.map((b) => b.short).join(', ') + '. A quote request or a copy of the LC documents cannot be sent to these banks.' }] : []),
    ...(noDocuments.length ? [{ to: '/admin/suppliers', tone: 'warn' as const, title: `${plural(noDocuments.length, 'active supplier')} with no documents required (46A)`, detail: noDocuments.map((s) => s.short).join(', ') + '. LC drafts cannot be made for these suppliers until the documents required are added.' }] : []),
    ...(draftSuppliers.length ? [{ to: '/admin/suppliers?status=Draft', tone: 'warn' as const, title: `${plural(draftSuppliers.length, 'supplier')} in draft`, detail: draftSuppliers.map((s) => s.short).join(', ') + '. A new trade is linked only to an active supplier.' }] : []),
    ...(emptyLists.length ? [{ to: emptyLists.includes('OGL statuses') && emptyLists.length === 1 ? '/admin/templates' : '/admin/rules', tone: 'info' as const, title: `The list of ${emptyLists.join(' and the list of ')} is empty`, detail: 'While a list is empty, users check that value by hand or type it.' }] : []),
  ];

  const masters: Area[] = [
    { to: '/admin/suppliers', icon: 'users', title: 'Suppliers', size: String(d.suppliers.length), about: 'LC type, issuing banks, documents required and additional conditions.' },
    { to: '/admin/banks', icon: 'bank', title: 'Banks and templates', size: String(d.banks.length), about: 'SWIFT, contact email, quote request template, LC document templates and LC field texts.' },
    { to: '/admin/vessels', icon: 'ship', title: 'Vessels', size: String(d.vessels.length), about: 'Vessel particulars, for reference. Step 3 reads the Q88 of each nomination.' },
    { to: '/admin/commodities', icon: 'box', title: 'Commodities', size: String(d.commodities.length), about: 'The list users choose from in step 1, with HS codes and quality standards.' },
    { to: '/admin/ports', icon: 'anchor', title: 'Ports', size: String(d.ports.length), about: 'Load and discharge ports with their codes. Step 3 matches the discharge port to this list.' },
  ];
  const setup: Area[] = [
    { to: '/admin/rules', icon: 'shield', title: 'Vessel checks', size: lists.data ? plural(lists.data.classSocieties.length, 'class society', 'class societies') : undefined, about: 'What step 3 checks, the approved class societies and the limits for vessel age and demurrage.' },
    { to: '/admin/templates', icon: 'template', title: 'Email templates and lists', about: 'Emails to finance and banks, company settings and OGL statuses.' },
    { to: '/admin/mailbox', icon: 'mail', title: 'Mailbox and reading', size: mb.data ? `${mb.data.thresholds.medium}% / ${mb.data.thresholds.high}%` : undefined, about: 'Mailbox connection and confidence thresholds.' },
  ];
  const access: Area[] = [
    { to: '/admin/users', icon: 'lock', title: 'Users and access', size: users.data ? String(users.data.filter((u) => u.active).length) + ' active' : undefined, about: 'Who can sign in and what each role can do.' },
    { to: '/admin/audit', icon: 'history', title: 'Audit log', about: 'Every change, with who made it and when.' },
  ];

  return (
    <div className="space-y-6">
      <PageHeader title="Admin" description="Masters, rules, templates and access. Every change here is recorded in the audit log." />
      <Card>
        <CardHeader title="Needs attention" meta={attention.length ? plural(attention.length, 'item') : undefined} />
        {attention.length === 0 ? (
          <p className="flex items-center gap-2 px-5 py-4 text-base text-ink-600"><Icon name="check" className="text-ok" />Nothing needs an admin right now.</p>
        ) : (
          <ul className="divide-y divide-line">
            {attention.map((a) => (
              <li key={a.title}>
                <Link to={a.to} className="flex items-start gap-3 px-5 py-3 hover:bg-surface-2 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-brand-500">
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
      <Group title="Rules and templates" areas={setup} />
      <Group title="Access and records" areas={access} />
      {audit.data && audit.data.length > 0 && (
        <Card>
          <CardHeader title="Latest changes" actions={<Link to="/admin/audit" className="text-sm font-medium text-brand-700 hover:underline">Open the audit log</Link>} />
          <ul className="divide-y divide-line">
            {audit.data.slice(0, 5).map((e, i) => (
              <li key={i} className="grid gap-1 px-5 py-3 sm:grid-cols-[11rem_1fr] sm:gap-4">
                <span className="num text-sm text-ink-500">{when(e.t)}</span>
                <span className="text-base"><span className="font-medium">{e.who}</span><span className="text-ink-600">: {e.what}</span></span>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </div>
  );
}
