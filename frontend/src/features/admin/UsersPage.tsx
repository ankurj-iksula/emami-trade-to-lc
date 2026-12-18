// Purpose: users and access. Users sign in with their Emami Microsoft 365 account; an admin invites
// them, sets their role and can switch an account off. The access tab sets what each role can do.
// Inputs: users and the role matrix. Output: saved users and access changes (all audit logged).
// Security: the Administrator role always keeps edit access to Admin so nobody locks the admins out.
import { useState } from 'react';
import { useAccess, useRoleMatrix, useSaveUser, useSetAccess, useUsers } from '@/api';
import type { Access, RoleMatrix, User } from '@/api/types';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Avatar, Badge, Empty, ErrorState, PageSkeleton } from '@/components/ui/display';
import { Select } from '@/components/ui/form';
import { ConfirmDialog, Drawer } from '@/components/ui/overlay';
import { Table, TBody, Td, Th, THead, Tr } from '@/components/ui/table';
import { TabPanel, Tabs } from '@/components/ui/Tabs';
import { notify, notifyError } from '@/components/ui/toast';
import { cn } from '@/lib/cn';
import { when } from '@/lib/format';
import { cleanDraft, MasterForm, MasterView, validateAll, type FieldDef } from './MasterForm';
import { AdminGate, AdminHeader, SearchBox, Toolbar, useUrlParam } from './shared';

const initials = (n: string) => n.split(/\s+/).map((w) => w[0]).join('').slice(0, 2).toUpperCase();
const ACCESS: { value: Access; label: string }[] = [{ value: 'edit', label: 'Can edit' }, { value: 'view', label: 'View only' }, { value: 'none', label: 'No access' }];
const ACCESS_TONE = { edit: 'text-ok', view: 'text-ink-800', none: 'text-ink-500' } as const;

function userFields(roles: string[]): FieldDef<User>[] {
  return [
    { key: 'name', label: 'Full name', required: true },
    { key: 'email', label: 'Work email', required: true, hint: 'Must be an Emami Agrotech work email address. Sign-in is through Microsoft 365.',
      validate: (v) => (/^[^@\s]+@emamiagrotech\.(com|example)$/i.test(String(v ?? '').trim()) ? undefined : 'Use an Emami Agrotech work email address.') },
    { key: 'role', label: 'Role', kind: 'select', required: true, options: roles.map((r) => ({ value: r, label: r })) },
    { key: 'title', label: 'Job title', required: true },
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
      onSuccess: () => { notify(adding ? `Invitation sent to ${u.email}` : `${u.name} saved`, { description: adding ? 'They can sign in with their Microsoft 365 account.' : undefined }); close(); },
      onError: notifyError,
    });
  };
  return (
    <Drawer open={open} onOpenChange={(o) => { if (!o) close(); }} title={adding ? 'Invite user' : user.name}
      description={adding ? 'The user gets an email and signs in with their Microsoft 365 account. No password is set here.' : `Last sign-in ${user.last ? when(user.last) : 'not yet'}.`}
      footer={canEdit
        ? <><Button onClick={close}>Cancel</Button><Button variant="primary" icon={adding ? 'send' : 'save'} busy={save.isPending} onClick={submit}>{adding ? 'Send invitation' : 'Save changes'}</Button></>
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
        {canEdit && <Button variant="primary" icon="plus" className="sm:order-last" onClick={() => setEdit({ adding: true, user: { id: 'u' + Date.now(), name: '', email: '', role: roles[0] ?? '', title: '', last: '', active: true } })}>Invite user</Button>}
      </Toolbar>
      <Table label="Users">
        <THead><Th>User</Th><Th>Role</Th><Th>Last sign-in</Th><Th>Status</Th><Th><span className="sr-only">Actions</span></Th></THead>
        <TBody>
          {list.map((u) => (
            <Tr key={u.id} onClick={() => setEdit({ user: u, adding: false })} >
              <Td label="User" strong><span className="flex min-w-0 items-center gap-3"><Avatar initials={initials(u.name)} /><span className="min-w-0">{u.name}<span className="block break-all text-sm font-normal text-ink-500">{u.email}</span></span></span></Td>
              <Td label="Role"><span>{u.role}<span className="block text-sm text-ink-500">{u.title}</span></span></Td>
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
  const { canEdit } = useAccess('admin');
  const set = useSetAccess();
  const adminRole = m.roles.indexOf('Administrator');
  const change = (a: number, r: number, x: Access) => {
    const prev = m.areas[a].access[r];
    set.mutate([a, r, x], {
      onSuccess: () => notify(`${m.roles[r]}: ${ACCESS.find((y) => y.value === x)?.label.toLowerCase()} on ${m.areas[a].area}`, { undo: () => set.mutate([a, r, prev], { onError: notifyError }) }),
      onError: notifyError,
    });
  };
  return (
    <Card>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[56rem] border-collapse text-left text-base" aria-label="Access by role">
          <thead><tr className="border-b border-line bg-surface-2">
            <th scope="col" className="sticky left-0 z-[1] h-10 bg-surface-2 px-5 text-sm font-medium text-ink-600">Area</th>
            {m.roles.map((r) => <th key={r} scope="col" className="h-10 px-2 text-sm font-medium text-ink-600">{r}</th>)}
          </tr></thead>
          <tbody>
            {m.areas.map((area, a) => (
              <tr key={area.area} className="border-b border-line last:border-b-0">
                <th scope="row" className="sticky left-0 z-[1] bg-surface px-5 py-3 text-base font-medium text-ink-950">{area.area}</th>
                {area.access.map((x, r) => {
                  const locked = r === adminRole && area.area.startsWith('Admin');
                  return (
                    <td key={r} className="px-2 py-2">
                      {locked ? <Badge tone="ok" icon="lock">Can edit</Badge>
                        : !canEdit ? <span className={cn('text-base', ACCESS_TONE[x])}>{ACCESS.find((y) => y.value === x)?.label}</span>
                        : <div className="w-32"><Select className={cn('h-8', ACCESS_TONE[x])} label={`${m.roles[r]} on ${area.area}`} value={x} onChange={(v) => change(a, r, v as Access)} options={/read only/i.test(m.roles[r]) ? ACCESS.filter((y) => y.value !== 'edit') : ACCESS} /></div>}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="border-t border-line bg-surface-2 px-5 py-3 text-sm text-ink-600">Changes apply at the user's next page load. The Administrator role always keeps edit access to Admin, and a read-only role can never be given edit access.</p>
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
