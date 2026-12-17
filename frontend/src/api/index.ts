// Purpose: picks the adapter (VITE_API_MODE=mock or live) and exposes TanStack Query hooks.
// Every screen reads through these hooks, so switching to the live backend changes no screen code.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import type { Api, MailPatch, MasterKind, MasterRow, TradeAction } from './contract';
import { liveApi } from './live';
import { mockApi } from './mock/adapter';
import type { Access, Area, DocumentKind, ExportView, Lists, MisFilters, ReportSchedule, Rule, Template, Thresholds, User } from './types';

export const api: Api = import.meta.env.VITE_API_MODE === 'live' ? liveApi : mockApi;
export const API_MODE = import.meta.env.VITE_API_MODE === 'live' ? 'live' : 'mock';

export const keys = {
  me: ['me'], mailbox: ['mailbox'], masters: ['masters'], rules: ['rules'], users: ['users'], roles: ['roles'],
  templates: ['templates'], audit: ['audit'], reports: ['reports'], trades: ['trades'], mails: ['mails'], lcs: ['lcs'], lists: ['lists'],
  trade: (id: string) => ['trade', id], mis: (f: MisFilters) => ['mis', f],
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
export const useTrades = () => useQuery({ queryKey: keys.trades, queryFn: api.trades });
export const useTrade = (id: string) => useQuery({ queryKey: keys.trade(id), queryFn: () => api.trade(id), retry: false });
export const useMails = () => useQuery({ queryKey: keys.mails, queryFn: api.mails });
export const useLcs = () => useQuery({ queryKey: keys.lcs, queryFn: api.lcs });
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
      for (const k of [keys.trades, keys.mails, keys.lcs, keys.audit, ['mis']]) qc.invalidateQueries({ queryKey: k });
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
export const useSaveMaster = () => useSave((k: MasterKind, r: MasterRow) => api.saveMaster(k, r), [keys.masters]);
export const useSaveRule = () => useSave((r: Rule) => api.saveRule(r), [keys.rules, ['trade']]);
export const useSaveTemplate = () => useSave((t: Template) => api.saveTemplate(t), [keys.templates]);
export const useSaveUser = () => useSave((u: User) => api.saveUser(u), [keys.users]);
export const useSetAccess = () => useSave((a: number, r: number, x: Access) => api.setAccess(a, r, x), [keys.roles]);
export const useSaveThresholds = () => useSave((t: Thresholds) => api.saveThresholds(t), [keys.mailbox, ['trade']]);
export const useProcessMails = () => useSave((ids: string[]) => api.processMails(ids), [keys.mails, keys.trades]);
export const useSyncMailbox = () => useSave(() => api.syncMailbox(), [keys.mailbox, keys.mails]);
export const useDownloadReport = () => useSave((id: string, f: Record<string, string>) => api.downloadReport(id, f), [keys.reports]);
export const useSaveReportSchedule = () => useSave((id: string, s: ReportSchedule | null) => api.saveReportSchedule(id, s), [keys.reports]);
export const useExportView = () => useSave((v: ExportView, f: Record<string, string>) => api.exportView(v, f), []);
export const useUpdateMail = () => useSave((id: string, p: MailPatch) => api.updateMail(id, p), [keys.mails, keys.trades, ['trade']]);
export const useUpload = () => useSave((f: File, k: DocumentKind, t?: string) => api.upload(f, k, t), [keys.mails, keys.trades, ['trade']]);
export const useSaveLists = () => useSave((l: Lists) => api.saveLists(l), [keys.lists, ['trade']]);
export const useUploadBankTemplate = () => useSave((b: string, f: File, k: string, n: string, r?: string) => api.uploadBankTemplate(b, f, k, n, r), [keys.masters, ['trade']]);
export const useRemoveBankTemplate = () => useSave((b: string, t: string) => api.removeBankTemplate(b, t), [keys.masters, ['trade']]);

export type { TradeAction } from './contract';
export { ApiError, fileUrl } from './contract';
