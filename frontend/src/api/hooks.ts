// System hooks shared by the whole app (deal and pricing hooks: dealHooks.ts, pricingHooks.ts).
import { useQuery } from '@tanstack/react-query'
import { api, unwrap } from './client'

export const queryKeys = {
  llmModels: ['llm-models'] as const,
}

export const useLlmModels = () =>
  useQuery({
    queryKey: queryKeys.llmModels,
    queryFn: () => unwrap(api.GET('/api/llm/models')),
    staleTime: Infinity,
  })
