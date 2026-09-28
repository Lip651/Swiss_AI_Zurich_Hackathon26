import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { useDealCopilotChat } from '../api/dealCopilot'
import { useSelectedModel } from '../model/context'
import { useDealViewer } from './context'
import { DealCopilotContext, type DealRef } from './copilotContext'
import DealCopilotPanel from './DealCopilotPanel'

/** One Deal Copilot conversation across the deal screens; ⌘K / Ctrl+K toggles the panel.
 *  Switching persona starts a new conversation (each person only sees their own deals). */
export default function DealCopilotProvider({ children }: { children: ReactNode }) {
  const chat = useDealCopilotChat()
  const { person } = useDealViewer()
  const { model } = useSelectedModel()
  const [open, setOpen] = useState(false)
  const [deal, setDeal] = useState<DealRef | null>(null)
  const clearRef = useRef(chat.clear)
  useEffect(() => { clearRef.current = chat.clear })

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); setOpen((v) => !v) }
      if (e.key === 'Escape') setOpen(false)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])
  useEffect(() => clearRef.current(), [person?.email])

  const value = useMemo(() => ({ open, setOpen, deal, setDeal }), [open, deal])
  return (
    <DealCopilotContext.Provider value={value}>
      {children}
      <DealCopilotPanel open={open} onClose={() => setOpen(false)} messages={chat.messages} busy={chat.busy}
        onSend={(text) => person && chat.send(text, { asUser: person.email, dealId: deal?.id, model })}
        onStop={chat.stop} onClear={chat.clear} deal={deal} onClearDeal={() => setDeal(null)} />
    </DealCopilotContext.Provider>
  )
}
