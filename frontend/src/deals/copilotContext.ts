import { createContext, useContext } from 'react'

export interface DealRef { id: string; number: number; title: string }

export interface DealCopilotState {
  open: boolean
  setOpen: (open: boolean) => void
  /** The deal on screen; the Copilot answers about it when set. */
  deal: DealRef | null
  setDeal: (deal: DealRef | null) => void
}

export const DealCopilotContext = createContext<DealCopilotState>({ open: false, setOpen: () => {}, deal: null, setDeal: () => {} })

export const useDealCopilot = () => useContext(DealCopilotContext)
