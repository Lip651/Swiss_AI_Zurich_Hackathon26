// React Query hooks for messages, the team workload and the knowledge base (one per backend endpoint).
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, unwrap } from './client'
import type { DraftRequest, MessageCreate } from './types'

// ------------------------------------------------------------------ messages

/** The viewer's channels with unread counts. Polled, so the sidebar badge and the list stay current. */
export const useChannels = (asUser: string | undefined) =>
  useQuery({
    queryKey: ['channels', asUser ?? ''],
    queryFn: () => unwrap(api.GET('/api/messages/channels', { params: { query: { as_user: asUser! } } })),
    enabled: !!asUser,
    refetchInterval: 10_000,
  })

export const useMessages = (asUser: string | undefined, channel: string | undefined) =>
  useQuery({
    queryKey: ['messages', asUser ?? '', channel ?? ''],
    queryFn: () => unwrap(api.GET('/api/messages', { params: { query: { as_user: asUser!, channel: channel! } } })),
    enabled: !!asUser && !!channel,
    refetchInterval: 10_000,
    retry: false,
  })

export const useSendMessage = () => {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: MessageCreate) => unwrap(api.POST('/api/messages', { body })),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['messages'] })
      qc.invalidateQueries({ queryKey: ['channels'] })
      qc.invalidateQueries({ queryKey: ['deal'] })  // an escalation is recorded in the deal's activity
    },
  })
}

export const useMarkChannelRead = () => {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: { by: string; channel: string }) => unwrap(api.POST('/api/messages/read', { body })),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['channels'] }),
  })
}

export const useDraftMessage = () =>
  useMutation({ mutationFn: (body: DraftRequest) => unwrap(api.POST('/api/messages/draft', { body })) })

// ------------------------------------------------------------------ team workload

export const useWorkload = (asUser: string | undefined) =>
  useQuery({
    queryKey: ['workload', asUser ?? ''],
    queryFn: () => unwrap(api.GET('/api/workload', { params: { query: { as_user: asUser! } } })),
    enabled: !!asUser,
    refetchInterval: 60_000,
  })

// ------------------------------------------------------------------ knowledge base (admin)

export const useKnowledge = (asUser: string | undefined) =>
  useQuery({
    queryKey: ['knowledge', asUser ?? ''],
    queryFn: () => unwrap(api.GET('/api/knowledge', { params: { query: { as_user: asUser! } } })),
    enabled: !!asUser,
  })

export const useKnowledgeSearch = () =>
  useMutation({ mutationFn: (body: { by: string; query: string }) => unwrap(api.POST('/api/knowledge/search', { body })) })

export const useKnowledgeSync = () => {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: { by: string }) => unwrap(api.POST('/api/knowledge/sync', { body })),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['knowledge'] })
      qc.invalidateQueries({ queryKey: ['deal-people'] })
      qc.invalidateQueries({ queryKey: ['cedents'] })
    },
  })
}
