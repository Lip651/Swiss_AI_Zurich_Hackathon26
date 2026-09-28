// Slide-in Deal Copilot: streaming answers from the underwriting guidelines and the deals the viewer may see.
import { ArrowUp, BookOpen, Briefcase, RotateCcw, Sparkles, Square, X } from 'lucide-react'
import { Fragment, useEffect, useRef, useState } from 'react'
import type { DealChatMessage } from '../api/dealCopilot'
import { Avatar } from '../components/people'
import { useSelectedModel } from '../model/context'
import { Cited } from './aiCards'
import { useDealViewer } from './context'
import type { DealRef } from './copilotContext'

const GENERAL_PROMPTS = [
  'Can we remove the cyber exclusion from a property treaty?',
  'What is the standard authority of an underwriter?',
  'What do we require for cat business in Japan?',
  'How does the triage gate work?',
]
const DEAL_PROMPTS = [
  'Summarise this deal in three bullets',
  'Which guidelines apply to this deal?',
  'What did we decide on this cedent before?',
  'What should I clarify with the broker?',
]

const GROUNDING_NOTE = {
  off_topic: "Outside the Copilot's scope: nothing was generated",
  deal: 'Based on this deal only: nothing matching in the guidelines or your deals',
  no_knowledge: 'Not in the guidelines or the deals you can see: nothing guessed',
} as const

/** Paragraphs and bullet lists with citations; **bold** kept simple. */
function Answer({ message }: { message: DealChatMessage }) {
  const sources = message.sources ?? []
  const blocks: { list: boolean; lines: string[] }[] = []
  for (const line of message.content.split('\n')) {
    const item = line.match(/^\s*(?:[-*•]|\d+[.)])\s+(.*)$/)
    const text = (item ? item[1] : line).replace(/\*\*/g, '').replace(/^#+\s*/, '')
    if (!text.trim()) continue
    const last = blocks.at(-1)
    if (item && last?.list) last.lines.push(text)
    else blocks.push({ list: !!item, lines: [text] })
  }
  return (
    <div className="flex flex-col gap-2">
      {blocks.map((b, i) => (b.list
        ? <ul key={i} className="flex list-disc flex-col gap-1 pl-5">{b.lines.map((l, j) => <li key={j}><Cited text={l} sources={sources} /></li>)}</ul>
        : <Fragment key={i}>{b.lines.map((l, j) => <p key={j}><Cited text={l} sources={sources} /></p>)}</Fragment>))}
    </div>
  )
}

function Bubble({ message }: { message: DealChatMessage }) {
  if (message.role === 'user') {
    return (
      <div className="animate-rise flex justify-end">
        <p className="max-w-[85%] rounded-2xl rounded-br-md bg-accent px-3.5 py-2 text-sm whitespace-pre-wrap text-white shadow-sm">{message.content}</p>
      </div>
    )
  }
  const sources = message.sources ?? []
  return (
    <div className="animate-rise flex gap-2.5">
      <Avatar name="Copilot" bot size="sm" />
      <div className="min-w-0 flex-1">
        <div className={`rounded-2xl rounded-tl-md px-3.5 py-2.5 text-sm leading-relaxed ${message.error ? 'bg-red-50 text-red-800' : 'bg-canvas'}`}>
          {message.content ? <Answer message={message} /> : message.streaming ? <span className="text-muted">…</span> : null}
          {message.streaming && message.content && <span className="ml-0.5 inline-block h-4 w-1.5 translate-y-0.5 animate-pulse bg-ai" />}
        </div>
        {!message.streaming && !message.error && message.grounding && message.grounding !== 'sources' && (
          <p className={`mt-1.5 inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] ${message.grounding === 'off_topic' ? 'bg-slate-100 text-slate-600' : 'bg-amber-50 text-amber-800'}`}>
            <BookOpen size={11} />{GROUNDING_NOTE[message.grounding]}
          </p>
        )}
        {sources.length > 0 && !message.error && !message.streaming && (
          <p className="mt-1.5 flex flex-wrap items-center gap-1 text-[11px] text-muted">
            <BookOpen size={11} />Sources given to the AI:
            {sources.map((s) => <span key={s.ref_id} title={s.title} className="rounded bg-canvas px-1 font-mono">{s.ref_id}</span>)}
          </p>
        )}
        {message.model && !message.streaming && <p className="mt-1 text-[10px] text-muted">{message.model}</p>}
      </div>
    </div>
  )
}

export default function DealCopilotPanel({ open, onClose, messages, busy, onSend, onStop, onClear, deal, onClearDeal }: {
  open: boolean
  onClose: () => void
  messages: DealChatMessage[]
  busy: boolean
  onSend: (text: string) => void
  onStop: () => void
  onClear: () => void
  deal: DealRef | null
  onClearDeal: () => void
}) {
  const { person } = useDealViewer()
  const { model } = useSelectedModel()
  const [draft, setDraft] = useState('')
  const scroller = useRef<HTMLDivElement>(null)
  const input = useRef<HTMLTextAreaElement>(null)
  useEffect(() => { scroller.current?.scrollTo({ top: scroller.current.scrollHeight, behavior: 'smooth' }) }, [messages])
  useEffect(() => { if (open) setTimeout(() => input.current?.focus(), 50) }, [open])

  const submit = () => {
    if (!draft.trim() || busy) return
    onSend(draft)
    setDraft('')
  }

  return (
    <aside aria-label="Deal Copilot" aria-hidden={!open}
      className={`fixed inset-y-0 right-0 z-40 flex w-full max-w-md flex-col border-l border-line bg-surface shadow-pop transition-transform duration-300 ${open ? 'translate-x-0' : 'pointer-events-none translate-x-full'}`}>
      <header className="flex items-center gap-3 border-b border-line bg-gradient-to-r from-ai-soft/70 to-accent-soft/60 px-4 py-3">
        <Avatar name="Copilot" bot size="md" />
        <div className="min-w-0 flex-1">
          <p className="font-semibold">Deal Copilot</p>
          <p className="truncate text-xs text-muted">Guidelines + the deals {person?.name.split(' ')[0] ?? 'you'} may see · {model ?? 'default model'}</p>
        </div>
        <button type="button" onClick={onClear} className="rounded-lg p-1.5 text-muted hover:bg-surface/70" title="New conversation"><RotateCcw size={16} /></button>
        <button type="button" onClick={onClose} className="rounded-lg p-1.5 text-muted hover:bg-surface/70" title="Close (Esc)"><X size={18} /></button>
      </header>
      {deal && (
        <div className="flex items-center gap-2 border-b border-line bg-accent-soft/40 px-4 py-2 text-xs">
          <Briefcase size={13} className="text-accent" />
          <span className="min-w-0 flex-1 truncate"><b>#{deal.number}</b> in context · {deal.title}</span>
          <button type="button" onClick={onClearDeal} className="text-muted hover:text-ink" aria-label="Remove deal context"><X size={13} /></button>
        </div>
      )}
      <div ref={scroller} className="flex-1 overflow-y-auto px-4 py-4">
        {messages.length === 0 ? (
          <div className="flex h-full flex-col justify-end gap-4 pb-2">
            <div>
              <span className="grid h-11 w-11 place-items-center rounded-2xl bg-gradient-to-br from-ai to-accent text-white shadow-pop"><Sparkles size={20} /></span>
              <p className="mt-3 text-lg font-semibold">Hi {person?.name.split(' ')[0] ?? 'there'}, how can I help?</p>
              <p className="text-sm text-muted">I answer from our underwriting guidelines and the deals you're allowed to see, and cite each source. If nothing matches I say so, and I decline questions outside underwriting work. I never decide: the gate and the CUO do.</p>
            </div>
            <div className="flex flex-col gap-2">
              {(deal ? DEAL_PROMPTS : GENERAL_PROMPTS).map((p) => (
                <button key={p} type="button" onClick={() => onSend(p)}
                  className="rounded-xl border border-line px-3 py-2 text-left text-sm transition hover:border-ai/40 hover:bg-ai-soft/40">{p}</button>
              ))}
            </div>
          </div>
        ) : <div className="flex flex-col gap-4">{messages.map((m) => <Bubble key={m.id} message={m} />)}</div>}
      </div>
      <form className="border-t border-line p-3" onSubmit={(e) => { e.preventDefault(); submit() }}>
        <div className="flex items-end gap-2 rounded-2xl border border-line bg-canvas px-3 py-2 focus-within:border-ai/50 focus-within:ring-2 focus-within:ring-ai/10">
          <label className="sr-only" htmlFor="deal-copilot-input">Message the Deal Copilot</label>
          <textarea id="deal-copilot-input" ref={input} rows={1} value={draft} placeholder={deal ? `Ask about #${deal.number}…` : 'Ask about deals, cedents or our guidelines…'}
            onChange={(e) => { setDraft(e.target.value); e.target.style.height = 'auto'; e.target.style.height = `${Math.min(e.target.scrollHeight, 140)}px` }}
            onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); submit() } }}
            className="max-h-36 min-h-6 flex-1 resize-none bg-transparent text-sm focus:outline-none" />
          {busy ? (
            <button type="button" onClick={onStop} className="grid h-8 w-8 place-items-center rounded-full bg-ink text-white" title="Stop"><Square size={12} /></button>
          ) : (
            <button type="submit" disabled={!draft.trim()} className="grid h-8 w-8 place-items-center rounded-full bg-gradient-to-br from-ai to-accent text-white transition disabled:opacity-40" title="Send (Enter)"><ArrowUp size={16} /></button>
          )}
        </div>
        <p className="mt-1.5 px-1 text-[10px] text-muted">Enter to send · AI can make mistakes: check the sources</p>
      </form>
    </aside>
  )
}
