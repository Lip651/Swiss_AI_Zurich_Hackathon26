// In-app inbox: hand-overs, assignments, "pricing ready". Refreshes every 20 s.
import { Bell, CheckCheck } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useMarkRead, useNotifications } from '../api/pricingHooks'
import { useDealViewer } from './context'

export default function NotificationBell() {
  const { person } = useDealViewer()
  const { data } = useNotifications(person?.email)
  const read = useMarkRead()
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const close = (e: MouseEvent) => { if (box.current && !box.current.contains(e.target as Node)) setOpen(false) }
    document.addEventListener('mousedown', close)
    return () => document.removeEventListener('mousedown', close)
  }, [])
  if (!person) return null
  const unread = data?.unread ?? 0
  return (
    <div ref={box} className="relative">
      <button type="button" onClick={() => setOpen(!open)} aria-label={`Notifications${unread ? `, ${unread} unread` : ''}`}
        className="relative grid h-9 w-9 place-items-center rounded-full border border-line bg-surface text-muted shadow-card transition hover:text-ink">
        <Bell size={16} />
        {unread > 0 && <span className="absolute -top-1 -right-1 grid h-4 min-w-4 place-items-center rounded-full bg-red-500 px-1 text-[10px] font-semibold text-white">{unread}</span>}
      </button>
      {open && (
        <div className="absolute right-0 z-50 mt-2 w-96 max-w-[calc(100vw-2rem)] overflow-hidden rounded-xl border border-line bg-surface shadow-pop">
          <div className="flex items-center justify-between border-b border-line px-4 py-2.5">
            <p className="text-sm font-semibold">Notifications</p>
            {unread > 0 && (
              <button type="button" onClick={() => read.mutate({ as_user: person.email, ids: null })} className="inline-flex items-center gap-1 text-xs text-muted hover:text-ink">
                <CheckCheck size={13} />Mark all read
              </button>
            )}
          </div>
          <ul className="max-h-96 divide-y divide-line overflow-y-auto">
            {!data?.items.length && <li className="px-4 py-6 text-center text-sm text-muted">Nothing yet.</li>}
            {data?.items.map((n) => (
              <li key={n.id}>
                <button type="button" className={`flex w-full gap-2.5 px-4 py-2.5 text-left transition hover:bg-canvas ${n.read_at ? '' : 'bg-accent-soft/40'}`}
                  onClick={() => { if (!n.read_at) read.mutate({ as_user: person.email, ids: [n.id] }); setOpen(false); if (n.link) navigate(n.link) }}>
                  <span className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${n.read_at ? 'bg-transparent' : 'bg-accent'}`} />
                  <span className="min-w-0">
                    <span className="block text-sm font-medium">{n.title}</span>
                    {n.body && <span className="block text-xs text-muted">{n.body}</span>}
                    <span className="block text-[11px] text-muted">{new Date(n.created_at).toLocaleString()}</span>
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}
