// In-app inbox: chat messages, hand-overs, assignments, "pricing ready". Refreshes every 10 s; anything new
// pops up as a toast (and as a desktop alert when the person allowed them and the tab is in the background).
import { Bell, BellRing, CheckCheck, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { useNavigate } from 'react-router-dom'
import { useMarkRead, useNotifications } from '../api/pricingHooks'
import type { AppNotification } from '../api/types'
import { useDealViewer } from './context'

const canAlert = () => typeof window !== 'undefined' && 'Notification' in window

/** New unread notifications since the inbox was first loaded for this person (none on the first load). */
function useNewArrivals(items: AppNotification[] | undefined, who: string | undefined) {
  const seen = useRef<{ who?: string; ids: Set<string> }>({ ids: new Set() })
  const [arrived, setArrived] = useState<AppNotification[]>([])
  useEffect(() => {
    if (!items) return
    const first = seen.current.who !== who
    const fresh = first ? [] : items.filter((n) => !n.read_at && !seen.current.ids.has(n.id))
    seen.current = { who, ids: new Set([...(first ? [] : seen.current.ids), ...items.map((n) => n.id)]) }
    if (!fresh.length) return
    setArrived((prev) => [...fresh, ...prev].slice(0, 3))
    if (canAlert() && Notification.permission === 'granted' && document.hidden) {
      for (const n of fresh.slice(0, 3)) new Notification(n.title, { body: n.body, tag: n.id })
    }
  }, [items, who])
  return [arrived, setArrived] as const
}

export default function NotificationBell() {
  const { person } = useDealViewer()
  const { data } = useNotifications(person?.email)
  const read = useMarkRead()
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const [arrived, setArrived] = useNewArrivals(data?.items, person?.email)
  const [permission, setPermission] = useState(canAlert() ? Notification.permission : 'denied')
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!arrived.length) return
    const timer = setTimeout(() => setArrived([]), 8000)
    return () => clearTimeout(timer)
  }, [arrived, setArrived])
  useEffect(() => {
    const close = (e: MouseEvent) => { if (box.current && !box.current.contains(e.target as Node)) setOpen(false) }
    document.addEventListener('mousedown', close)
    return () => document.removeEventListener('mousedown', close)
  }, [])
  if (!person) return null
  const unread = data?.unread ?? 0
  const openItem = (n: AppNotification) => {
    if (!n.read_at) read.mutate({ as_user: person.email, ids: [n.id] })
    setOpen(false)
    setArrived((prev) => prev.filter((x) => x.id !== n.id))
    if (n.link) navigate(n.link)
  }
  return (
    <div ref={box} className="relative">
      {/* In a portal: the header's backdrop blur would otherwise pin "fixed" to the header and clip the toasts. */}
      {arrived.length > 0 && createPortal(
        <div className="fixed top-20 right-4 z-50 flex w-96 max-w-[calc(100vw-2rem)] flex-col gap-2" role="status" aria-live="polite">
          {arrived.map((n) => (
            <div key={n.id} className="flex items-start gap-2 rounded-xl border border-line bg-surface p-3 shadow-pop">
              <BellRing size={16} className="mt-0.5 shrink-0 text-accent" />
              <button type="button" onClick={() => openItem(n)} className="min-w-0 flex-1 text-left">
                <span className="block text-sm font-medium">{n.title}</span>
                {n.body && <span className="block truncate text-xs text-muted">{n.body}</span>}
              </button>
              <button type="button" aria-label="Dismiss" onClick={() => setArrived((prev) => prev.filter((x) => x.id !== n.id))} className="rounded p-0.5 text-muted hover:text-ink"><X size={14} /></button>
            </div>
          ))}
        </div>,
        document.body,
      )}
      <button type="button" onClick={() => setOpen(!open)} aria-label={`Notifications${unread ? `, ${unread} unread` : ''}`}
        className="relative grid h-9 w-9 place-items-center rounded-full border border-line bg-surface text-muted shadow-card transition hover:text-ink">
        <Bell size={16} />
        {unread > 0 && <span className="absolute -top-1 -right-1 grid h-4 min-w-4 place-items-center rounded-full bg-red-500 px-1 text-[10px] font-semibold text-white">{unread}</span>}
      </button>
      {open && (
        <div className="absolute right-0 z-50 mt-2 w-96 max-w-[calc(100vw-2rem)] overflow-hidden rounded-xl border border-line bg-surface shadow-pop">
          <div className="flex items-center justify-between border-b border-line px-4 py-2.5">
            <p className="text-sm font-semibold">Notifications</p>
            {permission === 'default' && (
              <button type="button" onClick={() => Notification.requestPermission().then(setPermission)} className="ml-auto mr-3 text-xs text-accent hover:underline">
                Desktop alerts
              </button>
            )}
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
                  onClick={() => openItem(n)}>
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
