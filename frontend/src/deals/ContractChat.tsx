// The small chat of each contract (all layers of a structure): the underwriter and the actuaries talk
// about the contract here. Every message notifies the deal's underwriter and the contract's first actuary.
import { MessagesSquare, Send } from 'lucide-react'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { useDealChat, usePostChat } from '../api/dealHooks'
import type { ChatMessage, Structure } from '../api/types'
import { Button, Card, ErrorBox } from '../components/ui'
import { contractGroups, layersLabel } from './contracts'
import { useDealViewer } from './context'
import { DEAL_ROLE_LABEL, STRUCTURE_LABEL_SHORT } from './labels'

type Contract = { structure: Structure; layer: number }

function Thread({ messages, you }: { messages: ChatMessage[]; you: string }) {
  const end = useRef<HTMLDivElement>(null)
  const last = messages.at(-1)?.id
  useEffect(() => { end.current?.scrollIntoView({ block: 'nearest' }) }, [last])
  if (!messages.length) return <p className="py-6 text-center text-sm text-muted">No messages yet. Ask a question about this contract.</p>
  return (
    <div className="flex max-h-80 flex-col gap-2 overflow-y-auto py-1 pr-1">
      {messages.map((m) => {
        const mine = m.author === you
        return (
          <div key={m.id} className={`flex flex-col ${mine ? 'items-end' : 'items-start'}`}>
            <span className="px-1 text-[11px] text-muted">
              {mine ? 'You' : m.author_name}{!mine && m.author_role ? ` · ${DEAL_ROLE_LABEL[m.author_role as keyof typeof DEAL_ROLE_LABEL] ?? m.author_role}` : ''}
              {' · '}{new Date(m.created_at).toLocaleString([], { dateStyle: 'short', timeStyle: 'short' })}
            </span>
            <p className={`max-w-[85%] rounded-2xl px-3 py-1.5 text-sm whitespace-pre-line ${mine ? 'rounded-br-sm bg-accent text-white' : 'rounded-bl-sm bg-canvas text-ink'}`}>{m.body}</p>
          </div>
        )
      })}
      <div ref={end} />
    </div>
  )
}

/** `contracts`: the deal's layers (or only those a pricing covers). One tab per contract. */
export default function ContractChatCard({ dealId, contracts, title = 'Contract chat' }: { dealId: string; contracts: Contract[]; title?: string }) {
  const { person } = useDealViewer()
  const { data } = useDealChat(dealId, person?.email)
  const post = usePostChat()
  const groups = contractGroups(contracts)
  const [picked, setPicked] = useState<Structure | null>(null)
  const [text, setText] = useState('')
  if (!person || !groups.length) return null
  const structure = picked && groups.some((g) => g.structure === picked) ? picked : groups[0].structure
  const messages = (data ?? []).filter((m) => m.structure === structure)
  const send = (e: FormEvent) => {
    e.preventDefault()
    if (!text.trim()) return
    post.mutate({ dealId, by: person.email, structure, body: text.trim() }, { onSuccess: () => setText('') })
  }
  return (
    <Card title={title} icon={<MessagesSquare size={15} />}>
      <div className="flex flex-col gap-3">
        {groups.length > 1 && (
          <div className="inline-flex max-w-full self-start overflow-x-auto rounded-lg border border-line bg-surface p-0.5">
            {groups.map((g) => {
              const n = (data ?? []).filter((m) => m.structure === g.structure).length
              return (
                <button key={g.structure} type="button" onClick={() => setPicked(g.structure)}
                  className={`rounded-md px-3 py-1 text-sm whitespace-nowrap transition ${g.structure === structure ? 'bg-ink text-white shadow-sm' : 'text-muted hover:text-ink'}`}>
                  {STRUCTURE_LABEL_SHORT[g.structure]} · {layersLabel(g.layers.map((c) => c.layer))}
                  {n > 0 && <span className="ml-1.5 rounded-full bg-black/10 px-1.5 text-[11px] tabular">{n}</span>}
                </button>
              )
            })}
          </div>
        )}
        {groups.length === 1 && <p className="text-xs text-muted">{STRUCTURE_LABEL_SHORT[structure]} · {layersLabel(groups[0].layers.map((c) => c.layer))}</p>}
        <Thread messages={messages} you={person.email} />
        <form onSubmit={send} className="flex items-end gap-2">
          <label className="sr-only" htmlFor={`chat-${dealId}`}>Message</label>
          <textarea id={`chat-${dealId}`} value={text} onChange={(e) => setText(e.target.value)} rows={2} maxLength={4000}
            onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) send(e) }}
            placeholder="Write about this contract (Enter to send, Shift+Enter for a new line)"
            className="min-w-0 flex-1 resize-none rounded-lg border border-line bg-surface px-3 py-2 text-sm focus:border-accent focus:outline-none" />
          <Button type="submit" icon={<Send size={14} />} disabled={!text.trim() || post.isPending}>Send</Button>
        </form>
        <ErrorBox error={post.error} />
        <p className="text-[11px] text-muted">The deal's underwriter and the contract's first actuary are notified of every message.</p>
      </div>
    </Card>
  )
}
