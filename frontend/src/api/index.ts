// Purpose: the TanStack Query hooks. Every screen reads and writes through these hooks.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import type { MailPatch, MasterKind, MasterRow, PlanAction, TradeAction } from './contract';
import { api } from '@/api/adapter';
import type { Area, Company, DocumentKind, ExportFilters, ExportView, Lists, MisFilters, ReportSchedule, Rule, Template, Thresholds, User } from './types';

export { api };

export const keys = {
  me: ['me'], mailbox: ['mailbox'], masters: ['masters'], rules: ['rules'], users: ['users'], roles: ['roles'],
  templates: ['templates'], audit: ['audit'], reports: ['reports'], trades: ['trades'], mails: ['mails'], lcs: ['lcs'], lists: ['lists'], company: ['company'], plan: ['plan'],
  planLine: (id: string) => ['plan', 'line', id], planColumns: (version: string) => ['plan', 'columns', version],
  // "1" and "T-1" name the same trade, so a typed address and the screen's own commands share one entry.
  trade: (id: string) => ['trade', /^\d+$/.test(id) ? `T-${id}` : id], mis: (f: MisFilters) => ['mis', f],
} as const;

export const useMe = () => useQuery({ queryKey: keys.me, queryFn: api.me, staleTime: Infinity });
export const useMailbox = () => useQuery({ queryKey: keys.mailbox, queryFn: api.mailboxSettings });
export const useMasters = () => useQuery({ queryKey: keys.masters, queryFn: api.masters, staleTime: 60_000 });
export const useRules = () => useQuery({ queryKey: keys.rules, queryFn: api.rules });
/** GET /users answers only for admins (admin edit). Asked only when allowed; `allowed` tells the screen. */
export const useUsers = () => {
  const allowed = useMe().data?.access.admin === 'edit';
  return { ...useQuery({ queryKey: keys.users, queryFn: api.users, enabled: allowed }), allowed };
};
export const useRoleMatrix = () => useQuery({ queryKey: keys.roles, queryFn: api.roleMatrix });
export const useTemplates = () => useQuery({ queryKey: keys.templates, queryFn: api.templates });
/** GET /audit answers only for the Audit role and admins (admin view or edit). Asked only when allowed. */
export const useAudit = () => {
  const a = useMe().data?.access.admin;
  const allowed = a === 'edit' || a === 'view';
  return { ...useQuery({ queryKey: keys.audit, queryFn: api.audit, enabled: allowed }), allowed };
};
export const useReports = () => useQuery({ queryKey: keys.reports, queryFn: api.reports, staleTime: Infinity });
/** True when the user works on trades. An administrator without a team role, such as the first one on
 *  a new server, sees only the Admin pages. Undefined while the user is loading. */
export const useHasTeam = () => {
  const me = useMe().data;
  return me && (['mailbox', 'trade', 'vessel', 'lc_plan', 'financing', 'lc', 'mis'] as Area[]).some((a) => me.access[a] !== 'none');
};
/** GET /trades and GET /mails answer only for users with a team role; for the others the lists are empty. */
export const useTrades = () => {
  const team = useHasTeam();
  return useQuery({ queryKey: team === false ? [...keys.trades, 'none'] : keys.trades, queryFn: () => (team ? api.trades() : Promise.resolve([])), enabled: team != null });
};
export const useTrade = (id: string) => useQuery({ queryKey: keys.trade(id), queryFn: () => api.trade(id), retry: false });
export const useMails = () => {
  const team = useHasTeam();
  return useQuery({ queryKey: team === false ? [...keys.mails, 'none'] : keys.mails, queryFn: () => (team ? api.mails() : Promise.resolve([])), enabled: team != null });
};
/** GET /lcs answers only for roles that may see LCs; for the others the list is simply empty. */
export const useLcs = () => {
  const a = useMe().data?.access.lc;
  return useQuery({ queryKey: [...keys.lcs, a === 'none'], queryFn: () => (a === 'none' ? Promise.resolve([]) : api.lcs()), enabled: a != null });
};
/** GET /plan answers only for roles that may see the LC plan. Asked only when allowed. */
export const usePlan = () => {
  const { canView: allowed } = useAccess('lc_plan');
  return { ...useQuery({ queryKey: keys.plan, queryFn: api.plan, enabled: allowed }), allowed };
};
export const usePlanLine = (id: string) => useQuery({ queryKey: keys.planLine(id), queryFn: () => api.planLine(id) });
export const usePlanColumns = (version: string, on: boolean) => useQuery({ queryKey: keys.planColumns(version), queryFn: () => api.planColumns(version), enabled: on, staleTime: 0 });
export const useCompany = () => useQuery({ queryKey: keys.company, queryFn: api.company, staleTime: 60_000 });
export const useLists = () => useQuery({ queryKey: keys.lists, queryFn: api.lists, staleTime: 60_000 });
export const useMis = (f: MisFilters) => useQuery({ queryKey: keys.mis(f), queryFn: () => api.mis(f), placeholderData: (prev) => prev });

/** What the signed-in user may do in an area. While loading, nothing is editable. */
export function useAccess(area: Area) {
  const me = useMe().data;
  const a = me?.access?.[area] ?? 'none';
  return { canView: a !== 'none', canEdit: a === 'edit', me };
}

/** Sends one trade command; on success the trade, lists and log refresh in place (no page jump). */
export function useTradeAction(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (a: TradeAction) => api.tradeAction(id, a),
    onSuccess: (detail) => {
      qc.setQueryData(keys.trade(id), detail);
      for (const k of [keys.plan, keys.trades, keys.mails, keys.lcs, keys.audit, ['mis']]) qc.invalidateQueries({ queryKey: k });
    },
  });
}

/** Sends one LC plan command. A line shows on its trade too, so the trades refresh with it. */
export function usePlanAction() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (a: PlanAction) => api.planAction(a),
    onSuccess: (plan) => {
      qc.setQueryData(keys.plan, plan);
      for (const k of [['plan', 'line'], ['plan', 'columns'], ['trade'], keys.trades, keys.lcs, keys.audit, ['mis']]) qc.invalidateQueries({ queryKey: k });
    },
  });
}

function useSave<A extends unknown[], R>(fn: (...a: A) => Promise<R>, invalidate: readonly (readonly string[])[]) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (args: A) => fn(...args),
    onSuccess: () => { for (const k of [...invalidate, keys.audit]) qc.invalidateQueries({ queryKey: k }); },
  });
}
export const useSaveMaster = () => useSave((k: MasterKind, r: MasterRow) => api.saveMaster(k, r), [keys.masters, keys.plan, ['trade']]);
export const useSaveRule = () => useSave((r: Rule) => api.saveRule(r), [keys.rules, ['trade']]);
export const useSaveTemplate = () => useSave((t: Template) => api.saveTemplate(t), [keys.templates]);
export const useSaveUser = () => useSave((u: User) => api.saveUser(u), [keys.users]);
export const useSaveThresholds = () => useSave((t: Thresholds) => api.saveThresholds(t), [keys.mailbox, ['trade']]);
export const useProcessMails = () => useSave((ids: string[]) => api.processMails(ids), [keys.mails, keys.trades, keys.plan]);
export const useSyncMailbox = () => useSave(() => api.syncMailbox(), [keys.mailbox, keys.mails, keys.plan]);
export const useDownloadReport = () => useSave((id: string, f: Record<string, string>) => api.downloadReport(id, f), [keys.reports]);
export const useSaveReportSchedule = () => useSave((id: string, s: ReportSchedule | null) => api.saveReportSchedule(id, s), [keys.reports]);
export const useExportView = () => useSave((v: ExportView, f: ExportFilters) => api.exportView(v, f), []);
export const useUpdateMail = () => useSave((id: string, p: MailPatch) => api.updateMail(id, p), [keys.mails, keys.trades, keys.plan, ['trade']]);
export const useUpload = () => useSave((f: File, k: DocumentKind, t?: string) => api.upload(f, k, t), [keys.mails, keys.trades, keys.plan, ['trade']]);
export const useSaveLists = () => useSave((l: Lists) => api.saveLists(l), [keys.lists, ['trade']]);
export const useSaveCompany = () => useSave((c: Omit<Company, 'mailDomain'>) => api.saveCompany(c), [keys.company, ['trade']]);
export const useUploadBankTemplate = () => useSave((b: string, f: File, k: string, n: string, r?: string) => api.uploadBankTemplate(b, f, k, n, r), [keys.masters, ['trade']]);
export const useRemoveBankTemplate = () => useSave((b: string, t: string) => api.removeBankTemplate(b, t), [keys.masters, ['trade']]);

export type { LineChanges, PlanAction, TradeAction } from './contract';
export { ApiError, fileUrl } from './contract';
