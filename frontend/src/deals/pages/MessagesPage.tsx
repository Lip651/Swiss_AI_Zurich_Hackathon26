// Team channels (country offices, pricing, everyone) and direct messages. Messages about a deal carry a
// link to it; escalations stand out. Opening a channel marks it read.
import { AlertTriangle, Building2, Hash, MessageSquare, Plus, Send, Users } from 'lucide-react'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useDealPeople } from '../../api/dealHooks'
import { useChannels, useMarkChannelRead, useMessages, useSendMessage } from '../../api/teamHooks'
import type { Channel, Message } from '../../api/types'
import { Avatar } from '../../components/people'
import { Button, Card, EmptyState, ErrorBox, Loading, PageHeader } from '../../components/ui'
import { useDealViewer } from '../context'
import { DEAL_ROLE_LABEL } from '../labels'

const dmWith = (a: string, b: string) => `dm:${[a.toLowerCase(), b.toLowerCase()].sort().join('|')}`

function ChannelIcon({ channel }: { channel: Pick<Channel, 'kind' | 'id'> }) {
  if (channel.kind === 'office') return <Building2 size={15} />
  if (channel.kind === 'team') return channel.id === 'team:pricing' ? <Hash size={15} /> : <Users size={15} />
  return <MessageSquare size={15} />
}

function Bubble({ m, mine }: { m: Message; mine: boolean }) {
  const escalation = m.kind === 'escalation'
  return (
    <div className={`flex gap-2.5 ${mine ? 'flex-row-reverse' : ''}`}>
      <Avatar name={m.sender_name} email={m.sender} size="sm" />
      <div className={`flex max-w-[80%] flex-col gap-1 ${mine ? 'items-end' : 'items-start'}`}>
        <span className="text-[11px] text-muted">
          {mine ? 'You' : m.sender_name}{!mine && m.sender_role ? ` · ${DEAL_ROLE_LABEL[m.sender_role]}` : ''}
          {' · '}{new Date(m.created_at).toLocaleString([], { dateStyle: 'short', timeStyle: 'short' })}
        </span>
        <div className={`rounded-2xl px-3 py-2 text-sm ${escalation ? 'bg-orange-50 text-ink ring-1 ring-orange-200'
          : mine ? 'rounded-br-sm bg-accent text-white' : 'rounded-bl-sm bg-canvas text-ink'}`}>
          {escalation && <p className="mb-1 flex items-center gap-1 text-[11px] font-semibold tracking-wide text-orange-700 uppercase"><AlertTriangle size={12} />Escalation</p>}
          <p className="whitespace-pre-line">{m.body}</p>
          {m.deal_id && (
            <Link to={`/deals/${m.deal_id}`} className={`mt-1.5 inline-block rounded-md px-2 py-0.5 text-xs font-medium ${mine && !escalation ? 'bg-white/20 text-white' : 'bg-surface text-accent ring-1 ring-line'}`}>
              #{m.deal_number} {m.deal_title}
            </Link>
          )}
        </div>
      </div>
    </div>
  )
}

function Conversation({ channel }: { channel: Channel }) {
  const { person } = useDealViewer()
  const { data, error, isLoading } = useMessages(person?.email, channel.id)
  const send = useSendMessage()
  const markRead = useMarkChannelRead()
  const [text, setText] = useState('')
  const end = useRef<HTMLDivElement>(null)
  const last = data?.at(-1)?.id
  useEffect(() => { end.current?.scrollIntoView({ block: 'nearest' }) }, [last])
  // Opening the channel (and every new message while it is open) marks it read.
  const { mutate: read } = markRead
  useEffect(() => {
    if (person && channel.unread > 0) read({ by: person.email, channel: channel.id })
  }, [person, channel.id, channel.unread, last, read])
  if (!person) return null
  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (!text.trim()) return
    send.mutate({ by: person.email, channel: channel.id, body: text.trim(), kind: 'message' }, { onSuccess: () => setText('') })
  }
  return (
    <Card title={channel.title} icon={<ChannelIcon channel={channel} />}
      actions={<span className="text-xs text-muted">{channel.subtitle} · {channel.members.length} members</span>}>
      <div className="flex flex-col gap-3">
        <div className="flex h-[55vh] flex-col gap-3 overflow-y-auto pr-1">
          {isLoading && <Loading />}
          <ErrorBox error={error} />
          {data?.length === 0 && <p className="m-auto text-sm text-muted">No messages yet. Say hello.</p>}
          {data?.map((m) => <Bubble key={m.id} m={m} mine={m.sender === person.email} />)}
          <div ref={end} />
        </div>
        <form onSubmit={submit} className="flex items-end gap-2">
          <label className="sr-only" htmlFor="message-text">Message</label>
          <textarea id="message-text" value={text} onChange={(e) => setText(e.target.value)} rows={2} maxLength={4000}
            onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) submit(e) }}
            placeholder={`Message ${channel.kind === 'dm' ? channel.title : channel.title} (Enter to send, Shift+Enter for a new line)`}
            className="min-w-0 flex-1 resize-none rounded-lg border border-line bg-surface px-3 py-2 text-sm focus:border-accent focus:outline-none" />
          <Button type="submit" icon={<Send size={14} />} disabled={!text.trim() || send.isPending}>Send</Button>
        </form>
        <ErrorBox error={send.error} />
        <p className="text-[11px] text-muted">
          To message or escalate about a specific deal, use <strong>Message / escalate</strong> on the deal: the message then links to it.
        </p>
      </div>
    </Card>
  )
}

function NewDirect({ onPick }: { onPick: (email: string) => void }) {
  const { person } = useDealViewer()
  const { data: people } = useDealPeople()
  return (
    <label className="flex items-center gap-2 text-xs text-muted">
      <Plus size={14} className="shrink-0" />
      <span className="sr-only">New direct message</span>
      <select value="" onChange={(e) => e.target.value && onPick(e.target.value)}
        className="min-w-0 flex-1 rounded-lg border border-line bg-surface px-2 py-1.5 text-sm text-ink focus:border-accent focus:outline-none">
        <option value="">New direct message…</option>
        {people?.filter((p) => p.email !== person?.email).map((p) => (
          <option key={p.email} value={p.email}>{p.name} · {DEAL_ROLE_LABEL[p.role]}</option>
        ))}
      </select>
    </label>
  )
}

export default function MessagesPage() {
  const { person } = useDealViewer()
  const { data: people } = useDealPeople()
  const { data: channels, error, isLoading } = useChannels(person?.email)
  const [params, setParams] = useSearchParams()
  const wanted = params.get('channel')
  const select = (id: string) => setParams({ channel: id }, { replace: true })
  if (!person) return <Loading />
  const listed = channels ?? []
  // A new direct conversation exists only once its first message is sent: show it as an empty channel until then.
  const draftDm = wanted?.startsWith('dm:') && !listed.some((c) => c.id === wanted) ? wanted : null
  const other = draftDm?.slice(3).split('|').find((e) => e !== person.email)
  const draftChannel: Channel | null = draftDm && other ? {
    id: draftDm, kind: 'dm', title: people?.find((p) => p.email === other)?.name ?? other, subtitle: 'Direct message',
    members: draftDm.slice(3).split('|'), message_count: 0, unread: 0, last_message: null,
  } : null
  const current = draftChannel ?? listed.find((c) => c.id === wanted) ?? listed[0]
  const teams = listed.filter((c) => c.kind !== 'dm')
  const direct = listed.filter((c) => c.kind === 'dm')
  const row = (c: Channel) => (
    <button key={c.id} type="button" onClick={() => select(c.id)}
      className={`flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-left transition ${current?.id === c.id ? 'bg-accent-soft ring-1 ring-accent/30' : 'hover:bg-canvas'}`}>
      <span className="text-muted"><ChannelIcon channel={c} /></span>
      <span className="min-w-0 flex-1">
        <span className={`block truncate text-sm ${c.unread ? 'font-semibold' : 'font-medium'}`}>{c.title}</span>
        <span className="block truncate text-[11px] text-muted">{c.last_message ? `${c.last_message.sender === person.email ? 'You' : c.last_message.sender_name}: ${c.last_message.body}` : c.subtitle}</span>
      </span>
      {c.unread > 0 && <span className="rounded-full bg-red-500 px-1.5 text-[11px] font-semibold text-white">{c.unread}</span>}
    </button>
  )
  return (
    <div className="flex flex-col gap-5">
      <PageHeader title="Messages" subtitle="Your country office, the pricing team, everyone, and direct messages. Direct messages and escalations also reach the bell." />
      <ErrorBox error={error} />
      {isLoading ? <Loading /> : (
        <div className="grid gap-5 lg:grid-cols-[18rem_1fr]">
          <Card padded={false}>
            <div className="flex flex-col gap-1 p-2">
              <p className="px-2.5 pt-1 text-[11px] font-semibold tracking-wider text-muted uppercase">Channels</p>
              {teams.map(row)}
              <p className="mt-2 px-2.5 text-[11px] font-semibold tracking-wider text-muted uppercase">Direct messages</p>
              {direct.map(row)}
              {draftChannel && row(draftChannel)}
              <div className="px-2.5 pt-1"><NewDirect onPick={(email) => select(dmWith(person.email, email))} /></div>
            </div>
          </Card>
          {current ? <Conversation key={current.id} channel={current} /> : (
            <EmptyState icon={<MessageSquare size={28} />} title="No channels">Pick someone to message.</EmptyState>
          )}
        </div>
      )}
    </div>
  )
}
