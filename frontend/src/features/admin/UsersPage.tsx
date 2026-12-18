// Purpose: users and access. Users sign in with their Emami Microsoft 365 account; an admin adds
// them, sets their role and can switch an account off. The access tab shows what each role can do.
// Inputs: users and the role matrix. Output: saved users (audit logged).
// Security: the access rules are fixed on the server, so the access tab is for reading only.
import { useState } from 'react';
import { useAccess, useRoleMatrix, useSaveUser, useUsers } from '@/api';
import type { Access, RoleMatrix, User } from '@/api/types';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Avatar, Badge, Empty, ErrorState, PageSkeleton } from '@/components/ui/display';
import { ConfirmDialog, Drawer } from '@/components/ui/overlay';
import { Table, TBody, Td, Th, THead, Tr } from '@/components/ui/table';
import { TabPanel, Tabs } from '@/components/ui/Tabs';
import { notify, notifyError } from '@/components/ui/toast';
import { cn } from '@/lib/cn';
import { when } from '@/lib/format';
import { cleanDraft, MasterForm, MasterView, validateAll, type FieldDef } from './MasterForm';
import { AdminGate, AdminHeader, SearchBox, Toolbar, useUrlParam } from './shared';

const initials = (n: string) => n.split(/\s+/).map((w) => w[0]).join('').slice(0, 2).toUpperCase();
const ACCESS: Record<Access, string> = { edit: 'Can edit', view: 'View only', none: 'No access' };
const ACCESS_TONE = { edit: 'text-ok', view: 'text-ink-800', none: 'text-ink-500' } as const;

function userFields(roles: string[]): FieldDef<User>[] {
  return [
    { key: 'name', label: 'Full name', required: true },
    { key: 'email', label: 'Work email', required: true, hint: 'Must be an Emami Agrotech work email address. Sign-in is through Microsoft 365.',
      validate: (v) => (/^[^@\s]+@emamiagrotech\.(com|example)$/i.test(String(v ?? '').trim()) ? undefined : 'Use an Emami Agrotech work email address.') },
    { key: 'role', label: 'Role', kind: 'select', required: true, options: roles.map((r) => ({ value: r, label: r })) },
    { key: 'active', label: 'Account is active', kind: 'switch' },
  ];
}

function UserDrawer({ user, adding, roles, onClose }: { user: User; adding: boolean; roles: string[]; onClose: () => void }) {
  const { canEdit } = useAccess('admin');
  const fields = userFields(roles);
  const [draft, setDraft] = useState<Record<string, unknown>>({ ...user });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [open, setOpen] = useState(true);
  /** Every way out uses this, so the same record can be opened again. */
  const close = () => { setOpen(false); setTimeout(onClose, 300); };
  const save = useSaveUser();
  const submit = () => {
    const errs = validateAll(fields, draft); setErrors(errs);
    if (Object.keys(errs).length) return;
    const u = cleanDraft(fields, draft);
    save.mutate([u], {
      onSuccess: () => { notify(adding ? `${u.name} added` : `${u.name} saved`, { description: adding ? 'They can now sign in with their Microsoft 365 account. Please tell them, because the system sends no email.' : undefined }); close(); },
      onError: notifyError,
    });
  };
  return (
    <Drawer open={open} onOpenChange={(o) => { if (!o) close(); }} title={adding ? 'Add user' : user.name}
      description={adding ? 'The user signs in with their Microsoft 365 account. No password is set here, and the system sends no email.' : `Last sign-in ${user.last ? when(user.last) : 'not yet'}.`}
      footer={canEdit
        ? <><Button onClick={close}>Cancel</Button><Button variant="primary" icon={adding ? 'plus' : 'save'} busy={save.isPending} onClick={submit}>{adding ? 'Add user' : 'Save changes'}</Button></>
        : <Button onClick={close}>Close</Button>}>
      {canEdit
        ? <MasterForm fields={fields} draft={draft} setDraft={(d) => { setDraft(d); if (Object.keys(errors).length) setErrors(validateAll(fields, d)); }} errors={errors} />
        : <MasterView fields={fields} draft={draft} />}
    </Drawer>
  );
}

function UsersTab({ users, roles }: { users: User[]; roles: string[] }) {
  const { canEdit } = useAccess('admin');
  const [q, setQ] = useUrlParam('q');
  const [edit, setEdit] = useState<{ user: User; adding: boolean } | null>(null);
  const [off, setOff] = useState<User | null>(null);
  const save = useSaveUser();
  const list = users.filter((u) => !q || `${u.name} ${u.email} ${u.role}`.toLowerCase().includes(q.toLowerCase()));
  const toggle = (u: User, active: boolean) => save.mutate([{ ...u, active }], {
    onSuccess: () => { setOff(null); notify(active ? `${u.name} can sign in again` : `${u.name} can no longer sign in`, { undo: () => save.mutate([u], { onError: notifyError }) }); },
    onError: notifyError,
  });
  return (
    <Card>
      <Toolbar count={`${list.length} of ${users.length} users`}>
        <SearchBox value={q} onChange={setQ} label="Search users" />
        {canEdit && <Button variant="primary" icon="plus" className="sm:order-last" onClick={() => setEdit({ adding: true, user: { id: 'u' + Date.now(), name: '', email: '', role: roles[0] ?? '', title: '', last: '', active: true } })}>Add user</Button>}
      </Toolbar>
      <Table label="Users">
        <THead><Th>User</Th><Th>Role</Th><Th>Last sign-in</Th><Th>Status</Th><Th><span className="sr-only">Actions</span></Th></THead>
        <TBody>
          {list.map((u) => (
            <Tr key={u.id} onClick={() => setEdit({ user: u, adding: false })} >
              <Td label="User" strong><span className="flex min-w-0 items-center gap-3"><Avatar initials={initials(u.name)} /><span className="min-w-0">{u.name}<span className="block break-all text-sm font-normal text-ink-500">{u.email}</span></span></span></Td>
              <Td label="Role">{u.role}</Td>
              <Td label="Last sign-in" className="num">{u.last ? when(u.last) : 'Not yet'}</Td>
              <Td label="Status">{u.active ? 'Active' : <Badge>Switched off</Badge>}</Td>
              <Td className="text-right">
                {canEdit && <Button size="sm" variant="ghost" onClick={(e) => { e.stopPropagation(); if (u.active) setOff(u); else toggle(u, true); }}>{u.active ? 'Switch off' : 'Switch on'}</Button>}
              </Td>
            </Tr>
          ))}
        </TBody>
      </Table>
      {edit && <UserDrawer key={edit.user.id} user={edit.user} adding={edit.adding} roles={roles} onClose={() => setEdit(null)} />}
      <ConfirmDialog open={!!off} onOpenChange={(o) => !o && setOff(null)} busy={save.isPending}
        opts={off && { title: `Switch off ${off.name}?`, body: 'They can no longer sign in. Their past actions stay in the audit log. You can switch the account on again at any time.', confirm: 'Switch off', danger: true }}
        onConfirm={() => off && toggle(off, false)} />
    </Card>
  );
}

function AccessTab({ m }: { m: RoleMatrix }) {
  return (
    <Card>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[56rem] border-collapse text-left text-base" aria-label="Access by role">
          <thead><tr className="border-b border-line bg-surface-2">
            <th scope="col" className="sticky left-0 z-[1] h-10 bg-surface-2 px-5 text-sm font-medium text-ink-600">Area</th>
            {m.roles.map((r) => <th key={r} scope="col" className="h-10 px-2 text-sm font-medium text-ink-600">{r}</th>)}
          </tr></thead>
          <tbody>
            {m.areas.map((area) => (
              <tr key={area.area} className="border-b border-line last:border-b-0">
                <th scope="row" className="sticky left-0 z-[1] bg-surface px-5 py-3 text-base font-medium text-ink-950">{area.area}</th>
                {area.access.map((x, r) => <td key={r} className={cn('px-2 py-3 text-base', ACCESS_TONE[x])}>{ACCESS[x]}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="border-t border-line bg-surface-2 px-5 py-3 text-sm text-ink-600">The access rules are fixed in this version and cannot be changed on this page. To give a user other access, change the role on the Users tab.</p>
    </Card>
  );
}

export default function UsersPage() {
  return <AdminGate title="Users and access"><UsersPageBody /></AdminGate>;
}

function UsersPageBody() {
  const users = useUsers(); const roles = useRoleMatrix();
  const [tab, setTab] = useUrlParam('tab', 'users');
  if (!users.allowed) return (
    <>
      <AdminHeader title="Users and access" />
      <Card><Empty icon="lock" title="Only an administrator can see users and access">Ask an administrator if you need a user added or a role changed.</Empty></Card>
    </>
  );
  if (users.isPending || roles.isPending) return <PageSkeleton />;
  if (users.error || roles.error) return <ErrorState error={users.error ?? roles.error} onRetry={() => { users.refetch(); roles.refetch(); }} />;
  return (
    <>
      <AdminHeader title="Users and access" description="Who can sign in, their role, and what each role can see and change." />
      <Tabs label="Users and access" value={tab} onChange={setTab} tabs={[{ value: 'users', label: 'Users', count: users.data.length }, { value: 'access', label: 'Access by role' }]}>
        <TabPanel value="users"><UsersTab users={users.data} roles={roles.data.roles} /></TabPanel>
        <TabPanel value="access"><AccessTab m={roles.data} /></TabPanel>
      </Tabs>
    </>
  );
}
