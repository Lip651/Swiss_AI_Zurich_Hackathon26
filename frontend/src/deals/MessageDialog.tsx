// "Message / escalate" on a deal: pick a person or a channel, let the AI draft the text from the deal's
// facts, edit it, send. The message links to the deal; an escalation is also recorded in its activity.
import { AlertTriangle, MessageSquare, Send, Sparkles, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useDealPeople } from '../api/dealHooks'
import { useDraftMessage, useSendMessage } from '../api/teamHooks'
import type { DealDetail } from '../api/types'
import { Button, ErrorBox, Field, inputClass } from '../components/ui'
import { useSelectedModel } from '../model/context'
import { useDealViewer } from './context'
import { DEAL_ROLE_LABEL } from './labels'

type Purpose = 'escalate' | 'question'

const OFFICES = ['CH', 'DE', 'FR', 'GB', 'US'] as const

export default function MessageDialog({ deal, onClose }: { deal: DealDetail; onClose: () => void }) {
  const { person } = useDealViewer()
  const { data: people } = useDealPeople()
  const { model } = useSelectedModel()
  const draft = useDraftMessage()
  const send = useSendMessage()
  const navigate = useNavigate()
  const cuo = people?.find((p) => p.role === 'cuo')
  const [to, setTo] = useState('')
  const [purpose, setPurpose] = useState<Purpose>('escalate')
  const [text, setText] = useState('')
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])
  if (!person) return null
  const target = to || (person.email === deal.underwriter ? cuo?.email : deal.underwriter) || cuo?.email || ''
  const channel = target.includes(':') ? target : `dm:${[person.email, target].sort().join('|')}`
  // People who may see the deal: everyone but underwriters of other country offices (the backend checks too).
  const recipients = (people ?? []).filter((p) => p.email !== person.email
    && (p.role !== 'underwriter' || p.countries.some((c) => deal.countries.includes(c))))
  const offices = OFFICES.filter((c) => deal.countries.includes(c))
  const submit = () => send.mutate(
    { by: person.email, channel, body: text.trim(), kind: purpose === 'escalate' ? 'escalation' : 'message', deal_id: deal.id },
    { onSuccess: () => { onClose(); navigate(`/deals/messages?channel=${encodeURIComponent(channel)}`) } },
  )
  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-ink/40 p-4" onClick={onClose}>
      <div role="dialog" aria-modal="true" aria-labelledby="message-dialog-title" onClick={(e) => e.stopPropagation()}
        className="flex w-full max-w-xl flex-col gap-4 rounded-2xl bg-surface p-5 shadow-pop">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2 id="message-dialog-title" className="flex items-center gap-2 font-semibold"><MessageSquare size={17} />Message about #{deal.number}</h2>
            <p className="text-xs text-muted">{deal.cedent} · {deal.name}</p>
          </div>
          <button type="button" onClick={onClose} aria-label="Close" className="rounded-lg p-1 text-muted hover:bg-canvas"><X size={18} /></button>
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="To">
            <select value={target} onChange={(e) => setTo(e.target.value)} className={inputClass}>
              <optgroup label="People">
                {recipients.map((p) => (
                  <option key={p.email} value={p.email}>{p.name} · {p.is_pricing_lead ? 'Pricing lead' : DEAL_ROLE_LABEL[p.role]}{p.email === deal.underwriter ? ' (deal underwriter)' : ''}</option>
                ))}
              </optgroup>
              <optgroup label="Channels">
                {offices.map((c) => <option key={c} value={`office:${c}`}>{c} office</option>)}
                <option value="team:pricing">Pricing team</option>
              </optgroup>
            </select>
          </Field>
          <Field label="Kind">
            <div className="inline-flex rounded-lg border border-line bg-surface p-0.5">
              {(['escalate', 'question'] as Purpose[]).map((p) => (
                <button key={p} type="button" onClick={() => setPurpose(p)}
                  className={`flex items-center gap-1 rounded-md px-3 py-1 text-sm transition ${purpose === p ? 'bg-ink text-white' : 'text-muted hover:text-ink'}`}>
                  {p === 'escalate' ? <><AlertTriangle size={13} />Escalation</> : 'Question'}
                </button>
              ))}
            </div>
          </Field>
        </div>
        <Field label="Message">
          <textarea value={text} onChange={(e) => setText(e.target.value)} rows={6} maxLength={4000}
            placeholder="Write it yourself, or let the AI draft it from the deal's facts."
            className={`${inputClass} resize-y`} />
        </Field>
        {draft.data && <p className="-mt-2 text-[11px] text-muted">Drafted by {draft.data.model === 'heuristic' ? 'a template (no AI available)' : draft.data.model}. Check it before sending.</p>}
        <ErrorBox error={draft.error ?? send.error} />
        <div className="flex flex-wrap justify-between gap-2">
          <Button variant="ai" icon={<Sparkles size={14} />} disabled={!target || draft.isPending}
            onClick={() => draft.mutate({ by: person.email, deal_id: deal.id, to: target, purpose, model }, { onSuccess: (d) => setText(d.body) })}>
            {draft.isPending ? 'Drafting…' : 'Draft with AI'}
          </Button>
          <div className="flex gap-2">
            <Button variant="ghost" onClick={onClose}>Cancel</Button>
            <Button icon={<Send size={14} />} disabled={!target || !text.trim() || send.isPending} onClick={submit}>
              {purpose === 'escalate' ? 'Send escalation' : 'Send'}
            </Button>
          </div>
        </div>
      </div>
    </div>
  )
}
