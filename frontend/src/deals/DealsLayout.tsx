// Shell of the reinsurance deal app: sidebar, header and "View as" switcher.
import { BarChart3, BookOpen, Calculator, CalendarDays, Check, ChevronDown, FilePlus2, Inbox, Landmark, MessageSquare, SlidersHorizontal, Sparkles, Users, X, type LucideIcon } from 'lucide-react'
import { useEffect, useState } from 'react'
import { NavLink, Outlet } from 'react-router-dom'
import { useDealPeople, useDeals, useMeetings } from '../api/dealHooks'
import { usePricings } from '../api/pricingHooks'
import { useChannels } from '../api/teamHooks'
import type { DealRole } from '../api/types'
import ModelPicker from '../components/ModelPicker'
import { Avatar } from '../components/people'
import { Pill } from '../components/ui'
import { useDealViewer } from './context'
import { useDealCopilot } from './copilotContext'
import NotificationBell from './NotificationBell'
import { DEAL_ROLE_LABEL, DEAL_ROLE_STYLE } from './labels'

type NavItem = { to: string; label: string; icon: LucideIcon; end?: boolean; roles?: DealRole[]; badge?: 'action' | 'flagged' | 'pricing' | 'messages' }

const NAV: NavItem[] = [
  { to: '/deals', label: 'Deals', icon: Inbox, end: true, badge: 'action' },
  { to: '/deals/meetings', label: 'Triage meetings', icon: CalendarDays, badge: 'flagged' },
  { to: '/deals/pricing', label: 'Pricing', icon: Calculator, badge: 'pricing' },
  { to: '/deals/messages', label: 'Messages', icon: MessageSquare, badge: 'messages' },
  { to: '/deals/workload', label: 'Team workload', icon: Users },
  { to: '/deals/dashboard', label: 'Dashboard', icon: BarChart3 },
  { to: '/deals/new', label: 'New deal', icon: FilePlus2, roles: ['assistant', 'admin'] },
  { to: '/deals/rules', label: 'Gate & priority rules', icon: SlidersHorizontal, roles: ['admin'] },
  { to: '/deals/knowledge', label: 'Knowledge base', icon: BookOpen, roles: ['admin'] },
]

const ROLE_ORDER: DealRole[] = ['assistant', 'underwriter', 'cuo', 'actuary', 'admin']
const ROLE_WHY: Record<DealRole, string> = {
  assistant: 'Creates deals and does the submission setup for the whole pool',
  underwriter: 'Sees deals of their country offices, submits to the gate, completes or declines',
  cuo: 'Runs the triage discussions: accept, accept with conditions, reject, send back',
  admin: 'Gate and priority rules; can act on any deal',
  actuary: 'Price contracts as first or reviewing actuary; one of them is the pricing lead',
}

function ActionBadge() {
  const { person } = useDealViewer()
  const { data } = useDeals(person && { as_user: person.email, view: 'action', limit: 1 })
  return data?.total ? <span className="ml-auto rounded-full bg-red-500 px-1.5 text-[11px] font-semibold text-white">{data.total}</span> : null
}

/** Pricing: the lead's unassigned queue, or an actuary's own open pricings (as first actuary or reviewer). */
function PricingBadge() {
  const { person, role } = useDealViewer()
  const asActuary = role === 'actuary'
  const { data: queue } = usePricings(person && (person.is_pricing_lead || role === 'admin') ? { as_user: person.email, view: 'queue', limit: 1 } : undefined)
  const { data: mine } = usePricings(person && asActuary ? { as_user: person.email, view: 'mine', limit: 1 } : undefined)
  const { data: review } = usePricings(person && asActuary ? { as_user: person.email, view: 'review', limit: 1 } : undefined)
  const n = (queue?.total ?? 0) + (mine?.total ?? 0) + (review?.total ?? 0)
  return n ? <span className="ml-auto rounded-full bg-red-500 px-1.5 text-[11px] font-semibold text-white">{n}</span> : null
}

/** Unread messages across the viewer's channels. */
function MessagesBadge() {
  const { person } = useDealViewer()
  const { data } = useChannels(person?.email)
  const n = data?.reduce((s, c) => s + c.unread, 0)
  return n ? <span className="ml-auto rounded-full bg-red-500 px-1.5 text-[11px] font-semibold text-white">{n}</span> : null
}

/** Deals whose deadline comes before their triage meeting. */
function FlaggedBadge() {
  const { person } = useDealViewer()
  const { data } = useMeetings(person?.email)
  const n = data?.needs_slot.length
  return n ? <span className="ml-auto rounded-full bg-red-500 px-1.5 text-[11px] font-semibold text-white" title="Deadline before the meeting">{n}</span> : null
}

function DealPersonaSwitcher() {
  const { data: people } = useDealPeople()
  const { person, setEmail } = useDealViewer()
  const [open, setOpen] = useState(false)
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false)
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])
  return (
    <>
      <button type="button" onClick={() => setOpen(true)}
        className="flex items-center gap-2 rounded-full border border-line bg-surface py-1 pr-3 pl-1 text-sm shadow-card transition hover:border-accent/40">
        {person && <Avatar name={person.name} email={person.email} size="xs" />}
        <span className="hidden max-w-40 truncate font-medium sm:inline">{person?.name ?? 'Choose persona'}</span>
        {person && <span className="hidden md:inline"><Pill className={DEAL_ROLE_STYLE[person.role]}>{DEAL_ROLE_LABEL[person.role]}</Pill></span>}
        <ChevronDown size={14} className="text-muted" />
      </button>
      {open && (
        <div className="fixed inset-0 z-50 flex items-start justify-center bg-ink/40 p-4 pt-[8vh] backdrop-blur-sm" onClick={() => setOpen(false)}>
          <div role="dialog" aria-modal="true" aria-label="Switch persona" onClick={(e) => e.stopPropagation()}
            className="animate-rise flex max-h-[80vh] w-full max-w-2xl flex-col overflow-hidden rounded-2xl bg-surface shadow-pop">
            <header className="flex items-start gap-3 border-b border-line px-5 py-4">
              <div className="flex-1">
                <p className="font-semibold">View the deal module as…</p>
                <p className="text-xs text-muted">No login in this prototype: pick anyone to see what they see and can do. All people and deals are synthetic.</p>
              </div>
              <button type="button" onClick={() => setOpen(false)} className="rounded-lg p-1.5 text-muted hover:bg-canvas" aria-label="Close"><X size={18} /></button>
            </header>
            <div className="overflow-y-auto px-5 py-4">
              {ROLE_ORDER.map((role) => {
                const group = people?.filter((p) => p.role === role) ?? []
                if (!group.length) return null
                return (
                  <section key={role} className="mb-4">
                    <p className="text-[11px] font-semibold tracking-wider text-muted uppercase">{DEAL_ROLE_LABEL[role]}{group.length > 1 ? 's' : ''}</p>
                    <p className="mb-1.5 text-xs text-muted">{ROLE_WHY[role]}</p>
                    <div className="grid gap-1 sm:grid-cols-2">
                      {group.map((p) => (
                        <button key={p.email} type="button" onClick={() => { setEmail(p.email); setOpen(false) }}
                          className={`flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-left transition ${person?.email === p.email ? 'bg-accent-soft ring-1 ring-accent/30' : 'hover:bg-canvas'}`}>
                          <Avatar name={p.name} email={p.email} size="sm" />
                          <span className="min-w-0 flex-1">
                            <span className="block truncate text-sm font-medium">{p.name}</span>
                            <span className="block truncate text-[11px] text-muted">{p.is_pricing_lead ? 'Pricing lead' : p.countries.length ? p.countries.join(' · ') : p.email}</span>
                          </span>
                          {person?.email === p.email && <Check size={15} className="text-accent" />}
                        </button>
                      ))}
                    </div>
                  </section>
                )
              })}
            </div>
          </div>
        </div>
      )}
    </>
  )
}

export default function DealsLayout() {
  const { person, role } = useDealViewer()
  const copilot = useDealCopilot()
  const visible = NAV.filter((n) => !n.roles || n.roles.includes(role))
  return (
    <div className="flex min-h-screen">
      <aside className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col bg-ink text-slate-300 md:flex">
        <div className="flex items-center gap-2.5 px-5 py-5">
          <span className="grid h-9 w-9 place-items-center rounded-xl bg-gradient-to-br from-ai to-accent text-white shadow-pop"><Landmark size={18} /></span>
          <div className="leading-tight">
            <p className="font-semibold text-white">Deal Triage</p>
            <p className="text-[11px] text-slate-400">Reinsurance underwriting</p>
          </div>
        </div>
        <nav className="flex flex-1 flex-col gap-0.5 overflow-y-auto px-3 pb-4">
          {visible.map(({ to, label, icon: Icon, end, badge }) => (
            <NavLink key={to} to={to} end={end}
              className={({ isActive }) => `flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition ${isActive ? 'bg-ink-2 font-medium text-white shadow-[inset_3px_0_0_var(--color-accent)]' : 'hover:bg-ink-2/70 hover:text-white'}`}>
              <Icon size={17} className="shrink-0 opacity-80" />
              {label}
              {badge === 'action' && <ActionBadge />}
              {badge === 'flagged' && <FlaggedBadge />}
              {badge === 'pricing' && <PricingBadge />}
              {badge === 'messages' && <MessagesBadge />}
            </NavLink>
          ))}
        </nav>
        <div className="border-t border-ink-3 px-5 py-3.5 text-xs">
          <p className="truncate font-medium text-white">{person?.name ?? '…'}</p>
          <p className="text-slate-500">{DEAL_ROLE_LABEL[role]}{person?.countries.length ? ` · ${person.countries.join(', ')}` : ''}</p>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex items-center gap-3 border-b border-line bg-surface/85 px-4 py-2.5 backdrop-blur md:px-6">
          <span className="font-semibold md:hidden">Deal Triage</span>
          <span className="hidden text-xs text-muted md:inline">Synthetic data only</span>
          <div className="ml-auto flex items-center gap-3">
            <span className="hidden md:contents"><ModelPicker /></span>
            <button type="button" onClick={() => copilot.setOpen(!copilot.open)} aria-label="Deal Copilot" title="Deal Copilot (⌘K)"
              className="inline-flex items-center gap-1.5 rounded-full bg-gradient-to-r from-ai to-accent px-3 py-1.5 text-sm font-medium text-white shadow-sm transition hover:brightness-110 sm:px-3.5">
              <Sparkles size={14} /><span className="hidden sm:inline">Copilot</span>
            </button>
            <NotificationBell />
            <DealPersonaSwitcher />
          </div>
        </header>
        <nav className="flex gap-1 overflow-x-auto border-b border-line bg-surface px-3 py-2 md:hidden">
          {visible.map(({ to, label, end }) => (
            <NavLink key={to} to={to} end={end}
              className={({ isActive }) => `rounded-md px-2.5 py-1 text-sm whitespace-nowrap ${isActive ? 'bg-accent-soft text-accent' : 'text-muted'}`}>{label}</NavLink>
          ))}
        </nav>
        <main className="mx-auto w-full max-w-[1500px] flex-1 p-4 md:p-6"><Outlet /></main>
      </div>
    </div>
  )
}
