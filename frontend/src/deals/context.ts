import { createContext, useContext } from 'react'
import type { DealPerson, DealRole } from '../api/types'

export interface DealViewer {
  /** The person the deal module is viewed as (demo stand-in for a login, separate from the IT desk's). */
  person: DealPerson | undefined
  role: DealRole
  setEmail: (email: string) => void
}

export const DealViewerContext = createContext<DealViewer>({ person: undefined, role: 'assistant', setEmail: () => {} })

export const useDealViewer = () => useContext(DealViewerContext)
