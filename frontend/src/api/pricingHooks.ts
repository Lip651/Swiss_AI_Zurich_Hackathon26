// React Query hooks for the pricing section and the in-app inbox.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, unwrap } from './client'
import type { Boost, NotificationPage, PricingListParams, PricingStep, PricingType, SplitPart } from './types'

export const pricingKeys = {
  list: (params: PricingListParams) => ['pricings', params] as const,
  one: (id: string, asUser: string) => ['pricing', id, asUser] as const,
  lead: ['pricing-lead'] as const,
  inbox: (asUser: string) => ['notifications', asUser] as const,
}

function useInvalidatePricing() {
  const qc = useQueryClient()
  return () => {
    for (const key of ['pricings', 'pricing', 'notifications', 'deal', 'deals', 'pricing-team', 'pricing-suggestions', 'pricing-insights']) qc.invalidateQueries({ queryKey: [key] })
  }
}

export const usePricings = (params: PricingListParams | undefined) =>
  useQuery({
    queryKey: pricingKeys.list(params ?? { as_user: '' }),
    queryFn: () => unwrap(api.GET('/api/pricing', { params: { query: params! } })),
    enabled: !!params?.as_user,
  })

export const usePricing = (id: string, asUser: string | undefined) =>
  useQuery({
    queryKey: pricingKeys.one(id, asUser ?? ''),
    queryFn: () => unwrap(api.GET('/api/pricing/{pricing_id}', { params: { path: { pricing_id: id }, query: { as_user: asUser! } } })),
    enabled: !!asUser,
    retry: false,
  })

export const useAssignPricing = () => {
  const invalidate = useInvalidatePricing()
  return useMutation({
    mutationFn: ({ id, ...body }: { id: string; by: string; pricing_type: PricingType; first_actuary: string; reviewer: string | null }) =>
      unwrap(api.POST('/api/pricing/{pricing_id}/assign', { params: { path: { pricing_id: id } }, body })),
    onSuccess: invalidate,
  })
}

export const usePricingStep = () => {
  const invalidate = useInvalidatePricing()
  return useMutation({
    mutationFn: ({ id, by, step }: { id: string; by: string; step: PricingStep }) =>
      unwrap(api.POST('/api/pricing/{pricing_id}/step', { params: { path: { pricing_id: id } }, body: { by, step } })),
    onSuccess: invalidate,
  })
}

export const useSetPricingDueDate = () => {
  const invalidate = useInvalidatePricing()
  return useMutation({
    mutationFn: ({ id, by, due_date }: { id: string; by: string; due_date: string }) =>
      unwrap(api.POST('/api/pricing/{pricing_id}/due-date', { params: { path: { pricing_id: id } }, body: { by, due_date } })),
    onSuccess: invalidate,
  })
}

export const useSetDealPricingDueDate = () => {
  const invalidate = useInvalidatePricing()
  return useMutation({
    mutationFn: ({ dealId, by, due_date }: { dealId: string; by: string; due_date: string }) =>
      unwrap(api.POST('/api/deals/{deal_id}/pricing-due-date', { params: { path: { deal_id: dealId } }, body: { by, due_date } })),
    onSuccess: invalidate,
  })
}

export const usePricingLead = () =>
  useQuery({ queryKey: pricingKeys.lead, queryFn: () => unwrap(api.GET('/api/pricing/lead')) })

export const useTakeLead = () => {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (by: string) => unwrap(api.POST('/api/pricing/lead', { body: { by } })),
    onSuccess: () => { qc.invalidateQueries({ queryKey: pricingKeys.lead }); qc.invalidateQueries({ queryKey: ['deal-people'] }); qc.invalidateQueries({ queryKey: ['pricing'] }) },
  })
}

export const useRevokeLead = () => {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (by: string) => unwrap(api.DELETE('/api/pricing/lead', { params: { query: { by } } })),
    onSuccess: () => { qc.invalidateQueries({ queryKey: pricingKeys.lead }); qc.invalidateQueries({ queryKey: ['deal-people'] }); qc.invalidateQueries({ queryKey: ['pricing'] }) },
  })
}

/** The in-app inbox, refreshed every 10 s so chat messages, hand-overs and "pricing ready" show up without reloading. */
export const useNotifications = (asUser: string | undefined) =>
  useQuery({
    queryKey: pricingKeys.inbox(asUser ?? ''),
    queryFn: () => unwrap(api.GET('/api/notifications', { params: { query: { as_user: asUser! } } })),
    enabled: !!asUser,
    refetchInterval: 10_000,
    refetchIntervalInBackground: true,  // desktop alerts while the tab is in the background
  })

export const useMarkRead = () => {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: { as_user: string; ids?: string[] | null }) => unwrap(api.POST('/api/notifications/read', { body })),
    // Read at once in the bell (badge and dots), before the server answers.
    onMutate: ({ as_user, ids }) => {
      const now = new Date().toISOString()
      qc.setQueryData<NotificationPage>(pricingKeys.inbox(as_user), (page) => {
        if (!page) return page
        const hit = (n: NotificationPage['items'][number]) => !n.read_at && (!ids || ids.includes(n.id))
        const marked = page.items.filter(hit).length
        return {
          items: page.items.map((n) => (hit(n) ? { ...n, read_at: now } : n)),
          unread: ids ? Math.max(0, page.unread - marked) : 0,
        }
      })
    },
    onSettled: () => qc.invalidateQueries({ queryKey: ['notifications'] }),
  })
}

// ------------------------------------------------------------------ assignment help

/** Ranked first actuaries and reviewers; `first` excludes that person from the reviewers. */
export const useSuggestions = (id: string, asUser: string | undefined, first?: string, enabled = true) =>
  useQuery({
    queryKey: ['pricing-suggestions', id, asUser ?? '', first ?? ''],
    queryFn: () => unwrap(api.GET('/api/pricing/{pricing_id}/suggestions', { params: { path: { pricing_id: id }, query: { as_user: asUser!, first: first || undefined } } })),
    enabled: enabled && !!asUser,
    placeholderData: (previous) => previous,  // keep the list while the reviewer ranking refreshes
  })

export const usePricingTeam = (enabled = true) =>
  useQuery({ queryKey: ['pricing-team'], queryFn: () => unwrap(api.GET('/api/pricing/team')), enabled })

export const usePreviousCandidates = (id: string, asUser: string | undefined, enabled: boolean) =>
  useQuery({
    queryKey: ['pricing-previous', id, asUser ?? ''],
    queryFn: () => unwrap(api.GET('/api/pricing/{pricing_id}/previous-candidates', { params: { path: { pricing_id: id }, query: { as_user: asUser! } } })),
    enabled: enabled && !!asUser,
  })

export const useSetPrevious = () => {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, by, previous_id }: { id: string; by: string; previous_id: string | null }) =>
      unwrap(api.POST('/api/pricing/{pricing_id}/previous', { params: { path: { pricing_id: id } }, body: { by, previous_id } })),
    onSuccess: () => { for (const key of ['pricing', 'pricings', 'pricing-previous', 'pricing-suggestions']) qc.invalidateQueries({ queryKey: [key] }) },
  })
}

export const usePricingInsights = (asUser: string | undefined) =>
  useQuery({
    queryKey: ['pricing-insights', asUser ?? ''],
    queryFn: () => unwrap(api.GET('/api/pricing/insights', { params: { query: { as_user: asUser! } } })),
    enabled: !!asUser,
  })

// ------------------------------------------------------------------ scope: merge, split, type (first actuary, before the hand-over)

export const useMergePricings = () => {
  const invalidate = useInvalidatePricing()
  return useMutation({
    mutationFn: ({ id, by, pricing_ids, part }: { id: string; by: string; pricing_ids: string[]; part?: string | null }) =>
      unwrap(api.POST('/api/pricing/{pricing_id}/merge', { params: { path: { pricing_id: id } }, body: { by, pricing_ids, part } })),
    onSuccess: invalidate,
  })
}

export const useSplitPricing = () => {
  const invalidate = useInvalidatePricing()
  return useMutation({
    mutationFn: ({ id, by, parts }: { id: string; by: string; parts: SplitPart[] }) =>
      unwrap(api.POST('/api/pricing/{pricing_id}/split', { params: { path: { pricing_id: id } }, body: { by, parts } })),
    onSuccess: invalidate,
  })
}

export const useChangePricingType = () => {
  const invalidate = useInvalidatePricing()
  return useMutation({
    mutationFn: ({ id, by, pricing_type }: { id: string; by: string; pricing_type: PricingType }) =>
      unwrap(api.POST('/api/pricing/{pricing_id}/type', { params: { path: { pricing_id: id } }, body: { by, pricing_type } })),
    onSuccess: invalidate,
  })
}

/** The lead places a repricing among the other pricings (boost) and releases it to the same actuaries. */
export const useReprioritise = () => {
  const invalidate = useInvalidatePricing()
  return useMutation({
    mutationFn: ({ id, by, boost, due_date }: { id: string; by: string; boost: Boost; due_date?: string | null }) =>
      unwrap(api.POST('/api/pricing/{pricing_id}/reprioritise', { params: { path: { pricing_id: id } }, body: { by, boost, due_date } })),
    onSuccess: invalidate,
  })
}
