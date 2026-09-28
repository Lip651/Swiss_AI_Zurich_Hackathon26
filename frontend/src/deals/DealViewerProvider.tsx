import { useMemo, useState, type ReactNode } from 'react'
import { useDealPeople } from '../api/dealHooks'
import { DealViewerContext } from './context'

const STORAGE_KEY = 'deal-view-as'
const DEFAULT_EMAIL = 'lena.vogel@alpinere.example'  // an underwriting assistant: where a deal starts

function readStored(): string {
  try {
    return localStorage.getItem(STORAGE_KEY) ?? DEFAULT_EMAIL
  } catch {
    return DEFAULT_EMAIL
  }
}

export default function DealViewerProvider({ children }: { children: ReactNode }) {
  const { data: people } = useDealPeople()
  const [email, setEmailState] = useState(readStored)
  const person = people?.find((p) => p.email === email) ?? people?.find((p) => p.email === DEFAULT_EMAIL) ?? people?.[0]

  const value = useMemo(
    () => ({
      person,
      role: person?.role ?? 'assistant',
      setEmail: (next: string) => {
        setEmailState(next)
        try {
          localStorage.setItem(STORAGE_KEY, next)
        } catch {
          /* storage unavailable */
        }
      },
    }),
    [person],
  )
  return <DealViewerContext.Provider value={value}>{children}</DealViewerContext.Provider>
}
