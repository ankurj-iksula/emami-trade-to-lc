// Purpose: picks the adapter (VITE_API_MODE=mock or live) and exposes TanStack Query hooks.
// Every screen reads through these hooks, so switching to the live backend changes no screen code.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import type { Api, MasterKind, MasterRow, TradeAction } from './contract';
import { liveApi } from './live';
import { mockApi } from './mock/adapter';
import type { Access, Rule, Template, Thresholds, User } from './types';

export const api: Api = import.meta.env.VITE_API_MODE === 'live' ? liveApi : mockApi;
export const API_MODE = import.meta.env.VITE_API_MODE === 'live' ? 'live' : 'mock';

export const keys = {
  me: ['me'], mailbox: ['mailbox'], masters: ['masters'], rules: ['rules'], users: ['users'], roles: ['roles'],
  templates: ['templates'], audit: ['audit'], reports: ['reports'], trades: ['trades'], mails: ['mails'], lcs: ['lcs'],
  trade: (id: string) => ['trade', id],
} as const;

export const useMe = () => useQuery({ queryKey: keys.me, queryFn: api.me, staleTime: Infinity });
export const useMailbox = () => useQuery({ queryKey: keys.mailbox, queryFn: api.mailboxSettings });
export const useMasters = () => useQuery({ queryKey: keys.masters, queryFn: api.masters, staleTime: 60_000 });
export const useRules = () => useQuery({ queryKey: keys.rules, queryFn: api.rules });
export const useUsers = () => useQuery({ queryKey: keys.users, queryFn: api.users });
export const useRoleMatrix = () => useQuery({ queryKey: keys.roles, queryFn: api.roleMatrix });
export const useTemplates = () => useQuery({ queryKey: keys.templates, queryFn: api.templates });
export const useAudit = () => useQuery({ queryKey: keys.audit, queryFn: api.audit });
export const useReports = () => useQuery({ queryKey: keys.reports, queryFn: api.reports, staleTime: Infinity });
export const useTrades = () => useQuery({ queryKey: keys.trades, queryFn: api.trades });
export const useTrade = (id: string) => useQuery({ queryKey: keys.trade(id), queryFn: () => api.trade(id), retry: false });
export const useMails = () => useQuery({ queryKey: keys.mails, queryFn: api.mails });
export const useLcs = () => useQuery({ queryKey: keys.lcs, queryFn: api.lcs });

/** Sends one trade command; on success the trade, lists and log refresh in place (no page jump). */
export function useTradeAction(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (a: TradeAction) => api.tradeAction(id, a),
    onSuccess: (detail) => {
      qc.setQueryData(keys.trade(id), detail);
      for (const k of [keys.trades, keys.mails, keys.lcs, keys.audit]) qc.invalidateQueries({ queryKey: k });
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
export const useDownloadReport = () => useSave((id: string, f: Record<string, string>) => api.downloadReport(id, f), []);

export type { TradeAction } from './contract';
export { ApiError } from './contract';
