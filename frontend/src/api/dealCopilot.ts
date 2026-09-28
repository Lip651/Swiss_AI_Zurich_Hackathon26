// Deal Copilot chat: POST /api/deals/copilot/stream returns server-sent events
// ("sources" first, then "token" chunks, then "done"). Same flow as copilot.ts, deal sources.
import { useCallback, useRef, useState } from 'react'
import { API_BASE } from './client'
import type { DealCopilotEvent, KnowledgeSource } from './types'

export interface DealChatMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  sources?: KnowledgeSource[]
  grounding?: DealCopilotEvent['grounding']
  streaming?: boolean
  error?: boolean
  model?: string
}

let counter = 0
const nextId = () => `d${Date.now()}-${counter++}`

export function useDealCopilotChat() {
  const [messages, setMessages] = useState<DealChatMessage[]>([])
  const [busy, setBusy] = useState(false)
  const abortRef = useRef<AbortController | null>(null)
  const current = useRef<DealChatMessage[]>([])
  const commit = (next: DealChatMessage[]) => { current.current = next; setMessages(next) }
  const update = (id: string, patch: (m: DealChatMessage) => Partial<DealChatMessage>) =>
    commit(current.current.map((m) => (m.id === id ? { ...m, ...patch(m) } : m)))

  const send = useCallback(async (question: string, opts: { asUser: string; dealId?: string | null; model?: string }) => {
    const text = question.trim()
    if (!text) return
    abortRef.current?.abort()
    const controller = new AbortController()
    abortRef.current = controller
    const user: DealChatMessage = { id: nextId(), role: 'user', content: text }
    const answer: DealChatMessage = { id: nextId(), role: 'assistant', content: '', streaming: true }
    const history = [...current.current, user].filter((m) => !m.error).map(({ role, content }) => ({ role, content }))
    commit([...current.current, user, answer])
    setBusy(true)
    try {
      const res = await fetch(`${API_BASE}/api/deals/copilot/stream`, {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ as_user: opts.asUser, messages: history, deal_id: opts.dealId ?? null, model: opts.model ?? null }),
        signal: controller.signal,
      })
      if (!res.ok || !res.body) throw new Error((await res.json().catch(() => null))?.detail ?? `Request failed (${res.status})`)
      const reader = res.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''
      for (;;) {
        const { value, done } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })
        let split = buffer.indexOf('\n\n')
        while (split >= 0) {
          const line = buffer.slice(0, split).split('\n').find((l) => l.startsWith('data: '))
          buffer = buffer.slice(split + 2)
          split = buffer.indexOf('\n\n')
          if (!line) continue
          const event = JSON.parse(line.slice(6)) as DealCopilotEvent
          if (event.type === 'sources') update(answer.id, () => ({ sources: event.sources, grounding: event.grounding }))
          if (event.type === 'token') update(answer.id, (m) => ({ content: m.content + (event.text ?? '') }))
          if (event.type === 'done') update(answer.id, () => ({ streaming: false, model: event.model ?? undefined }))
          if (event.type === 'error') update(answer.id, () => ({ streaming: false, error: true, content: event.text ?? 'Something went wrong' }))
        }
      }
      update(answer.id, () => ({ streaming: false }))
    } catch (err) {
      if (!controller.signal.aborted) {
        update(answer.id, () => ({ streaming: false, error: true, content: err instanceof Error ? err.message : String(err) }))
      }
    } finally {
      if (abortRef.current === controller) setBusy(false)
    }
  }, [])

  const stop = () => { abortRef.current?.abort(); setBusy(false); commit(current.current.map((m) => ({ ...m, streaming: false }))) }
  const clear = () => { stop(); commit([]) }
  return { messages, busy, send, stop, clear }
}
