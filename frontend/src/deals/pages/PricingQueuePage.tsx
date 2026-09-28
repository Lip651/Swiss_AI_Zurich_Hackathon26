import { Crown, Inbox, Search } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { usePricingLead, usePricings, useRevokeLead, useTakeLead } from '../../api/pricingHooks'
import type { PricingListParams, PricingView } from '../../api/types'
import { Button, EmptyState, ErrorBox, Loading, PageHeader } from '../../components/ui'
import { Countries, Deadline, PriorityMeter } from '../components'
import { useDealViewer } from '../context'
import { extraLines, PRICING_TYPE_LABEL, short } from '../labels'
import { TeamLoadCard } from '../pricing/assist'
import { ActuaryCell, PricingStatusPill } from '../pricing/components'

type Sort = NonNullable<PricingListParams['sort']>
type Tab = { view: PricingView; label: string; hint: string }

const QUEUE: Tab = { view: 'queue', label: 'To assign', hint: 'Contracts ready for pricing, and repricings asked at referral to prioritise, highest priority first.' }
const MINE: Tab = { view: 'mine', label: 'My pricings', hint: 'Pricings where you are the first actuary.' }
const REVIEW: Tab = { view: 'review', label: 'To review', hint: 'Pricings where you are the reviewing actuary. You can start once the first actuary hands over.' }
const ALL: Tab = { view: 'all', label: 'All pricings', hint: 'Every open pricing.' }

function LeadBar() {
  const { person, role } = useDealViewer()
  const { data } = usePricingLead()
  const take = useTakeLead()
  const revoke = useRevokeLead()
  const lead = data?.lead
  const isLead = lead?.email === person?.email
  return (
    <div className="flex flex-wrap items-center gap-3 rounded-xl border border-line bg-surface px-4 py-2.5 text-sm shadow-card">
      <Crown size={16} className="text-amber-500" />
      <span>Pricing lead: <b>{lead ? (isLead ? 'you' : lead.name) : 'nobody'}</b></span>
      {role === 'actuary' && !isLead && person && (
        <Button variant="secondary" className="py-1 text-xs" disabled={take.isPending} onClick={() => take.mutate(person.email)}>
          Act as pricing lead
        </Button>
      )}
      {(role === 'admin' || isLead) && lead && person && (
        <Button variant="ghost" className="py-1 text-xs" disabled={revoke.isPending} onClick={() => revoke.mutate(person.email)}>
          {isLead ? 'Step down' : 'Revoke'}
        </Button>
      )}
      <span className="text-xs text-muted">Any pricing actuary can step in as lead (e.g. while the lead is away); it moves to them.</span>
      <ErrorBox error={take.error ?? revoke.error} />
    </div>
  )
}

function TabCount({ view, asUser }: { view: PricingView; asUser: string }) {
  const { data } = usePricings({ as_user: asUser, view, limit: 1 })
  if (data?.total === undefined) return null
  return <span className={`ml-1.5 rounded-full px-1.5 text-[11px] tabular ${view !== 'all' && data.total ? 'bg-red-500 text-white' : 'bg-black/5'}`}>{data.total}</span>
}

export default function PricingQueuePage() {
  const { person, role } = useDealViewer()
  const navigate = useNavigate()
  const isLead = !!person?.is_pricing_lead
  const tabs: Tab[] = role === 'actuary' ? [...(isLead ? [QUEUE] : []), MINE, REVIEW, ALL] : role === 'admin' ? [QUEUE, ALL] : [ALL]
  const [picked, setView] = useState<PricingView | null>(null)  // null: the role's first tab (the lead's queue, else my pricings)
  const view = picked && tabs.some((t) => t.view === picked) ? picked : tabs[0].view
  const [sort, setSort] = useState<Sort>('priority_score')
  const [q, setQ] = useState('')
  const [showDone, setShowDone] = useState(false)
  const { data, isLoading, error } = usePricings(person && {
    as_user: person.email, view, sort, q: q || undefined, include_completed: showDone, limit: 300,
  })

  return (
    <div className="flex flex-col gap-5">
      <PageHeader title="Pricing" subtitle={tabs.find((t) => t.view === view)?.hint ?? (role === 'underwriter' ? 'Pricings of the deals covering your countries.' : undefined)} />
      <LeadBar />
      {(isLead || role === 'admin') && <TeamLoadCard />}
      <div className="flex flex-wrap items-center gap-3">
        <div className="inline-flex max-w-full overflow-x-auto rounded-lg border border-line bg-surface p-0.5 shadow-card">
          {tabs.map((t) => (
            <button key={t.view} type="button" onClick={() => setView(t.view)}
              className={`rounded-md px-3 py-1.5 text-sm whitespace-nowrap transition ${view === t.view ? 'bg-ink text-white shadow-sm' : 'text-muted hover:text-ink'}`}>
              {t.label}{person && <TabCount view={t.view} asUser={person.email} />}
            </button>
          ))}
        </div>
        <div className="ml-auto flex flex-wrap items-center gap-2">
          <label className="relative" htmlFor="pricing-search">
            <span className="sr-only">Search</span>
            <Search size={15} className="pointer-events-none absolute top-2.5 left-2.5 text-muted" />
            <input id="pricing-search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search cedent or programme"
              className="w-56 rounded-lg border border-line bg-surface py-1.5 pr-3 pl-8 text-sm focus:border-accent focus:outline-none" />
          </label>
          <label className="flex items-center gap-1.5 text-sm text-muted" htmlFor="pricing-done">
            <input id="pricing-done" type="checkbox" checked={showDone} onChange={(e) => setShowDone(e.target.checked)} className="accent-[var(--color-accent)]" />
            Show completed
          </label>
          <label className="sr-only" htmlFor="pricing-sort">Sort</label>
          <select id="pricing-sort" value={sort} onChange={(e) => setSort(e.target.value as Sort)} className="rounded-lg border border-line bg-surface px-2 py-1.5 text-sm">
            <option value="priority_score">Sort: priority</option>
            <option value="due_date">Sort: pricing due date</option>
            <option value="number">Sort: newest</option>
          </select>
        </div>
      </div>

      <ErrorBox error={error} />
      {isLoading && <Loading />}
      {data && data.items.length === 0 && (
        <EmptyState icon={<Inbox size={28} />} title={view === 'queue' ? 'Nothing to assign' : 'No pricings here'}>
          Contracts arrive here when their deal's triage is completed.
        </EmptyState>
      )}
      {data && data.items.length > 0 && (
        <div className="overflow-hidden rounded-xl border border-line bg-surface shadow-card">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[1040px] text-left text-sm">
              <thead className="border-b border-line bg-canvas/60 text-[11px] font-semibold tracking-wider text-muted uppercase">
                <tr>
                  <th className="py-2.5 pr-3 pl-5">Priority</th>
                  <th className="px-3 py-2.5">Contract</th>
                  <th className="px-3 py-2.5">Pricing due</th>
                  <th className="px-3 py-2.5">Quote deadline</th>
                  <th className="px-3 py-2.5">Type</th>
                  <th className="px-3 py-2.5">Actuaries</th>
                  <th className="px-3 py-2.5">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {data.items.map((p) => (
                  <tr key={p.id} className="group cursor-pointer transition hover:bg-accent-soft/40" onClick={() => navigate(`/deals/pricing/${p.id}`)}>
                    <td className="py-3 pr-3 pl-5 whitespace-nowrap"><PriorityMeter score={p.priority_score} /></td>
                    <td className="max-w-md px-3 py-3">
                      <p className="font-medium text-ink group-hover:text-accent">{p.cedent} · {p.programme}</p>
                      <p className="mt-0.5 flex flex-wrap items-center gap-1.5 font-mono text-[11px] text-muted">
                        P-{p.number} · {p.scope_label}{extraLines(p) && ` · ${extraLines(p)}`} · EUR {short(p.premium_share_eur)} · <Countries codes={p.countries} />
                      </p>
                    </td>
                    <td className="px-3 py-3"><Deadline date={p.due_date} /></td>
                    <td className="px-3 py-3 text-xs text-muted">{p.quote_deadline ?? '–'}</td>
                    <td className="px-3 py-3 text-xs">
                      {p.pricing_type ? PRICING_TYPE_LABEL[p.pricing_type] : <span className="text-muted">suggested: {p.suggested_type ? PRICING_TYPE_LABEL[p.suggested_type] : '–'}</span>}
                    </td>
                    <td className="px-3 py-3"><ActuaryCell pricing={p} you={person?.email} /></td>
                    <td className="px-3 py-3"><PricingStatusPill pricing={p} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="border-t border-line px-5 py-2 text-xs text-muted">{data.total} pricings</p>
        </div>
      )}
    </div>
  )
}
