// React Query hooks for the reinsurance deal module (one per backend endpoint, like hooks.ts).
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, API_BASE, ApiError, unwrap } from './client'
import type { CountryCode, DealCreate, DealDecision, DealListParams, DealReferralAction, DealRules, DealUpdate, FileKind, LineOfBusiness, ShareEntry, Structure } from './types'

export const dealKeys = {
  reference: ['deal-reference'] as const,
  people: ['deal-people'] as const,
  cedents: ['cedents'] as const,
  rules: ['deal-rules'] as const,
  deals: (params: DealListParams) => ['deals', params] as const,
  deal: (id: string, asUser: string) => ['deal', id, asUser] as const,
  meetings: (asUser: string) => ['deal-meetings', asUser] as const,
  candidates: (asUser: string, q: ContractCandidateQuery) => ['deal-candidates', asUser, q] as const,
  similar: (id: string, asUser: string) => ['deal-similar', id, asUser] as const,
}

export const useDealReference = () =>
  useQuery({ queryKey: dealKeys.reference, queryFn: () => unwrap(api.GET('/api/deals/reference')), staleTime: Infinity })

export const useDealPeople = () =>
  useQuery({ queryKey: dealKeys.people, queryFn: () => unwrap(api.GET('/api/deals/people')), staleTime: 60_000 })

export const useCedents = () =>
  useQuery({ queryKey: dealKeys.cedents, queryFn: () => unwrap(api.GET('/api/deals/cedents')), staleTime: 60_000 })

export const useDealRules = () =>
  useQuery({ queryKey: dealKeys.rules, queryFn: () => unwrap(api.GET('/api/deals/rules')) })

export const useDeals = (params: DealListParams | undefined) =>
  useQuery({
    queryKey: dealKeys.deals(params ?? { as_user: '' }),
    queryFn: () => unwrap(api.GET('/api/deals', { params: { query: params! } })),
    enabled: !!params?.as_user,
  })

export const useDeal = (dealId: string, asUser: string | undefined) =>
  useQuery({
    queryKey: dealKeys.deal(dealId, asUser ?? ''),
    queryFn: () => unwrap(api.GET('/api/deals/{deal_id}', { params: { path: { deal_id: dealId }, query: { as_user: asUser! } } })),
    enabled: !!asUser,
    retry: false,
  })

function useInvalidateDeals() {
  const qc = useQueryClient()
  return () => {
    qc.invalidateQueries({ queryKey: ['deals'] })
    qc.invalidateQueries({ queryKey: ['deal'] })
    qc.invalidateQueries({ queryKey: ['deal-meetings'] })
    qc.invalidateQueries({ queryKey: ['pricings'] })
    qc.invalidateQueries({ queryKey: ['notifications'] })
    qc.invalidateQueries({ queryKey: ['deal-insights'] })
  }
}

// ------------------------------------------------------------------ triage meetings

export const useMeetings = (asUser: string | undefined) =>
  useQuery({
    queryKey: dealKeys.meetings(asUser ?? ''),
    queryFn: () => unwrap(api.GET('/api/deals/meetings', { params: { query: { as_user: asUser! } } })),
    enabled: !!asUser,
  })

/** Book an ad-hoc triage slot (at: 'YYYY-MM-DDTHH:MM' in desk time) or cancel it (at: null). */
export const useBookAdhoc = () => {
  const invalidate = useInvalidateDeals()
  return useMutation({
    mutationFn: ({ dealId, by, at }: { dealId: string; by: string; at: string | null }) =>
      unwrap(api.POST('/api/deals/{deal_id}/adhoc', { params: { path: { deal_id: dealId } }, body: { by, at } })),
    onSuccess: invalidate,
  })
}

export const useSetMeetingSlot = () => {
  const qc = useQueryClient()
  const invalidate = useInvalidateDeals()
  return useMutation({
    mutationFn: ({ email, by, weekday, time }: { email: string; by: string; weekday: number | null; time: string | null }) =>
      unwrap(api.PUT('/api/deals/people/{email}/meeting', { params: { path: { email } }, body: { by, weekday, time } })),
    onSuccess: () => { qc.invalidateQueries({ queryKey: dealKeys.people }); invalidate() },
  })
}

export const useCreateDeal = () => {
  const invalidate = useInvalidateDeals()
  return useMutation({
    mutationFn: (body: DealCreate) => unwrap(api.POST('/api/deals', { body })),
    onSuccess: invalidate,
  })
}

export const useUpdateDeal = () => {
  const invalidate = useInvalidateDeals()
  return useMutation({
    mutationFn: ({ dealId, body }: { dealId: string; body: DealUpdate }) =>
      unwrap(api.PUT('/api/deals/{deal_id}', { params: { path: { deal_id: dealId } }, body })),
    onSuccess: invalidate,
  })
}

/** Workflow actions that only need "who" plus a few fields: assign, submit, complete, decline, decide. */
export const useDealAction = () => {
  const invalidate = useInvalidateDeals()
  return useMutation({
    mutationFn: (a:
      | { dealId: string; action: 'submit'; by: string }
      | { dealId: string; action: 'complete'; by: string; note?: string }
      | { dealId: string; action: 'assign'; by: string; underwriter: string }
      | { dealId: string; action: 'decline'; by: string; reason: string }
      | ({ dealId: string; action: 'decision' } & DealDecision)
      | ({ dealId: string; action: 'referral'; decision: DealReferralAction['action'] } & Omit<DealReferralAction, 'action'>)
      | { dealId: string; action: 'quote' | 'fots' | 'write' | 'response'; by: string; shares: ShareEntry[]; note?: string | null; offer_deadline?: string | null }
      | { dealId: string; action: 'fot_reprice'; by: string; notes: string; pricing_ids: string[]; due_date: string | null; referral_again: boolean }
      | { dealId: string; action: 'sap_registered'; by: string; sap_numbers?: { contract_id: string; sap_number: string }[] }) => {
      const path = { params: { path: { deal_id: a.dealId } } }
      switch (a.action) {
        case 'submit': return unwrap(api.POST('/api/deals/{deal_id}/submit', { ...path, body: { by: a.by } }))
        case 'complete': return unwrap(api.POST('/api/deals/{deal_id}/complete', { ...path, body: { by: a.by, note: a.note } }))
        case 'assign': return unwrap(api.POST('/api/deals/{deal_id}/assign', { ...path, body: { by: a.by, underwriter: a.underwriter } }))
        case 'decline': return unwrap(api.POST('/api/deals/{deal_id}/decline', { ...path, body: { by: a.by, reason: a.reason } }))
        case 'decision': {
          const { dealId: _id, action: _a, ...body } = a
          return unwrap(api.POST('/api/deals/{deal_id}/decision', { ...path, body }))
        }
        case 'quote': return unwrap(api.POST('/api/deals/{deal_id}/quote', { ...path, body: { by: a.by, shares: a.shares, note: a.note } }))
        case 'fots': return unwrap(api.POST('/api/deals/{deal_id}/fots', { ...path, body: { by: a.by, shares: a.shares, note: a.note, offer_deadline: a.offer_deadline } }))
        case 'write': return unwrap(api.POST('/api/deals/{deal_id}/write', { ...path, body: { by: a.by, shares: a.shares, note: a.note } }))
        case 'response': return unwrap(api.POST('/api/deals/{deal_id}/response', { ...path, body: { by: a.by, shares: a.shares } }))
        case 'fot_reprice': {
          const { dealId: _id, action: _a, ...body } = a
          return unwrap(api.POST('/api/deals/{deal_id}/fot-repricing', { ...path, body }))
        }
        case 'sap_registered': return unwrap(api.POST('/api/deals/{deal_id}/sap-registered', { ...path, body: { by: a.by, sap_numbers: a.sap_numbers ?? [] } }))
        case 'referral': {
          const { dealId: _id, action: _a, decision, ...rest } = a
          return unwrap(api.POST('/api/deals/{deal_id}/referral', { ...path, body: { ...rest, action: decision } }))
        }
      }
    },
    onSuccess: invalidate,
  })
}

export const useUploadDealFile = () => {
  const invalidate = useInvalidateDeals()
  return useMutation({
    // Multipart upload: plain fetch, openapi-fetch doesn't build FormData bodies.
    mutationFn: async ({ dealId, by, kind, file }: { dealId: string; by: string; kind: FileKind; file: File }) => {
      const form = new FormData()
      form.append('by', by)
      form.append('kind', kind)
      form.append('file', file)
      const response = await fetch(`${API_BASE}/api/deals/${dealId}/files`, { method: 'POST', body: form })
      if (!response.ok) throw new ApiError(response.status, await response.json().catch(() => null))
      return response.json()
    },
    onSuccess: invalidate,
  })
}

export const useDeleteDealFile = () => {
  const invalidate = useInvalidateDeals()
  return useMutation({
    mutationFn: ({ dealId, fileId, by }: { dealId: string; fileId: string; by: string }) =>
      api.DELETE('/api/deals/{deal_id}/files/{file_id}', { params: { path: { deal_id: dealId, file_id: fileId }, query: { by } } })
        .then(({ response, error }) => { if (!response.ok) throw new ApiError(response.status, error) }),
    onSuccess: invalidate,
  })
}

export const sapExportUrl = (dealId: string, asUser: string) =>
  `${API_BASE}/api/deals/${dealId}/sap-export?as_user=${encodeURIComponent(asUser)}`

export const dealFileUrl = (dealId: string, fileId: string, asUser: string) =>
  `${API_BASE}/api/deals/${dealId}/files/${fileId}?as_user=${encodeURIComponent(asUser)}`

export const useUpdateDealRules = () => {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ by, rules }: { by: string; rules: DealRules }) => unwrap(api.PUT('/api/deals/rules', { body: { by, rules } })),
    onSuccess: () => qc.invalidateQueries(),  // rules feed everything: priorities, EUR amounts, the gate preview, actuary capacity
  })
}

// ------------------------------------------------------------------ AI (reads and drafts; people decide)

export const useExtractSubmission = () =>
  useMutation({
    mutationFn: (body: { by: string; text: string }) => unwrap(api.POST('/api/deals/extract', { body })),
  })

export type ContractCandidateQuery = {
  name: string
  cedent: string
  structure?: Structure
  countries: CountryCode[]
  lines: LineOfBusiness[]
  exclude?: string
}

/** Past contracts like the one being set up, closest first (best contract per deal). Needs a cedent or a deal name. */
export const useContractCandidates = (asUser: string | undefined, q: ContractCandidateQuery) =>
  useQuery({
    queryKey: dealKeys.candidates(asUser ?? '', q),
    queryFn: () => unwrap(api.GET('/api/deals/contract-candidates', { params: { query: { as_user: asUser!, ...q } } })),
    enabled: !!asUser && (q.cedent.length >= 3 || q.name.length >= 3),
    staleTime: 30_000,
    placeholderData: (previous) => previous,  // keep the list while the next one loads
  })

export const fetchRenewalTemplate = (dealId: string, asUser: string) =>
  unwrap(api.GET('/api/deals/{deal_id}/renewal-template', { params: { path: { deal_id: dealId }, query: { as_user: asUser } } }))

export const useSimilarDeals = (dealId: string, asUser: string | undefined) =>
  useQuery({
    queryKey: dealKeys.similar(dealId, asUser ?? ''),
    queryFn: () => unwrap(api.GET('/api/deals/{deal_id}/similar', { params: { path: { deal_id: dealId }, query: { as_user: asUser! } } })),
    enabled: !!asUser,
    staleTime: 60_000,
  })

export const useDraftBriefing = () => {
  const invalidate = useInvalidateDeals()
  return useMutation({
    mutationFn: ({ dealId, by }: { dealId: string; by: string }) =>
      unwrap(api.POST('/api/deals/{deal_id}/briefing', { params: { path: { deal_id: dealId } }, body: { by } })),
    onSuccess: invalidate,
  })
}

// ------------------------------------------------------------------ dashboard

export const useDealInsights = (asUser: string | undefined) =>
  useQuery({
    queryKey: ['deal-insights', asUser ?? ''],
    queryFn: () => unwrap(api.GET('/api/deals/insights', { params: { query: { as_user: asUser! } } })),
    enabled: !!asUser,
  })

// ------------------------------------------------------------------ contract chat

/** Every message of a deal's contract chats. Polled, so a new message shows up without reloading. */
export const useDealChat = (dealId: string, asUser: string | undefined) =>
  useQuery({
    queryKey: ['deal-chat', dealId, asUser ?? ''],
    queryFn: () => unwrap(api.GET('/api/deals/{deal_id}/chat', { params: { path: { deal_id: dealId }, query: { as_user: asUser! } } })),
    enabled: !!asUser,
    refetchInterval: 10_000,
  })

export const usePostChat = () => {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ dealId, ...body }: { dealId: string; by: string; contract_id: string; body: string }) =>
      unwrap(api.POST('/api/deals/{deal_id}/chat', { params: { path: { deal_id: dealId } }, body })),
    onSuccess: (_, { dealId }) => qc.invalidateQueries({ queryKey: ['deal-chat', dealId] }),
  })
}
