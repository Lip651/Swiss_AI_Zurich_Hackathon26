import { Crown, Inbox, Search } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { usePricingLead, usePricings, useRevokeLead, useTakeLead } from '../../api/pricingHooks'
import type { PricingListParams, PricingStatusFilter, PricingView } from '../../api/types'
import { Button, EmptyState, ErrorBox, Loading, PageHeader } from '../../components/ui'
import { Countries, Deadline, PriorityMeter } from '../components'
import { useDealViewer } from '../context'
import { extraLines, PRICING_TYPE_LABEL, short } from '../labels'
import { TeamLoadCard } from '../pricing/assist'
import { ActuaryCell, PricingStatusPill } from '../pricing/components'

type Sort = NonNullable<PricingListParams['sort']>
type StatusTab = { status: PricingStatusFilter; label: string; hint: string }

// One view of every pricing, filtered by status (and, for actuaries, by whose it is).
const STATUS_TABS: StatusTab[] = [
  { status: 'open', label: 'All open', hint: 'Every pricing not completed yet, highest priority first.' },
  { status: 'to_assign', label: 'To assign', hint: 'Contracts ready for pricing: the pricing lead assigns the type and the actuaries.' },
  { status: 'repricing', label: 'Repricing', hint: 'Asked again at referral or per the FOTs: the pricing lead re-prioritises and releases them.' },
  { status: 'assigned', label: 'Assigned', hint: 'Assigned, the first actuary has not started yet.' },
  { status: 'in_progress', label: 'In progress', hint: 'In preparation, handed over or in review.' },
  { status: 'completed', label: 'Completed', hint: 'Priced: both actuaries done (roll-forwards: the first actuary). Latest first.' },
  { status: 'any', label: 'All', hint: 'Every pricing, whatever its status.' },
]
const WHOSE: { view: PricingView; label: string }[] = [
  { view: 'mine', label: 'My pricings (first actuary)' }, { view: 'review', label: 'My reviews' }, { view: 'all', label: 'Everyone' },
]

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

export default function PricingQueuePage() {
  const { person, role } = useDealViewer()
  const navigate = useNavigate()
  const isLead = !!person?.is_pricing_lead
  const [picked, setStatus] = useState<PricingStatusFilter | null>(null)  // null: the lead's (and admin's) "To assign", else "All open"
  const status: PricingStatusFilter = picked ?? (isLead || role === 'admin' ? 'to_assign' : 'open')
  // Actuaries start on their own pricings; the lead on everyone's, since "To assign" has no actuary yet.
  const [pickedView, setView] = useState<PricingView | null>(null)
  const view: PricingView = pickedView ?? (isLead ? 'all' : 'mine')
  const [sort, setSort] = useState<Sort>('priority_score')
  const [q, setQ] = useState('')
  const whose = role === 'actuary' ? view : 'all'
  const { data, isLoading, error } = usePricings(person && {
    as_user: person.email, view: whose, status, sort, q: q || undefined, limit: 300,
  })
  const counts = data?.counts ?? {}
  const tabs = STATUS_TABS.filter((t) => t.status !== 'repricing' || counts.repricing || status === 'repricing')
  const hint = STATUS_TABS.find((t) => t.status === status)?.hint

  return (
    <div className="flex flex-col gap-5">
      <PageHeader title="Pricing" subtitle={role === 'underwriter' ? `Pricings of the deals covering your countries. ${hint ?? ''}` : hint} />
      <LeadBar />
      {(isLead || role === 'admin') && <TeamLoadCard />}
      <div className="flex flex-wrap items-center gap-3">
        <div role="tablist" aria-label="Status" className="inline-flex max-w-full overflow-x-auto rounded-lg border border-line bg-surface p-0.5 shadow-card">
          {tabs.map((t) => {
            const n = counts[t.status]
            const alert = n > 0 && (t.status === 'repricing' || (t.status === 'to_assign' && (isLead || role === 'admin')))
            return (
              <button key={t.status} type="button" role="tab" aria-selected={status === t.status} onClick={() => setStatus(t.status)}
                className={`rounded-md px-3 py-1.5 text-sm whitespace-nowrap transition ${status === t.status ? 'bg-ink text-white shadow-sm' : 'text-muted hover:text-ink'}`}>
                {t.label}
                {n !== undefined && <span className={`ml-1.5 rounded-full px-1.5 text-[11px] tabular ${alert ? 'bg-red-500 text-white' : status === t.status ? 'bg-white/20' : 'bg-black/5'}`}>{n}</span>}
              </button>
            )
          })}
        </div>
        <div className="ml-auto flex flex-wrap items-center gap-2">
          {role === 'actuary' && (
            <>
              <label className="sr-only" htmlFor="pricing-whose">Whose pricings</label>
              <select id="pricing-whose" value={view} onChange={(e) => setView(e.target.value as PricingView)} className="rounded-lg border border-line bg-surface px-2 py-1.5 text-sm">
                {WHOSE.map((w) => <option key={w.view} value={w.view}>{w.label}</option>)}
              </select>
            </>
          )}
          <label className="relative" htmlFor="pricing-search">
            <span className="sr-only">Search</span>
            <Search size={15} className="pointer-events-none absolute top-2.5 left-2.5 text-muted" />
            <input id="pricing-search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search cedent or programme"
              className="w-56 rounded-lg border border-line bg-surface py-1.5 pr-3 pl-8 text-sm focus:border-accent focus:outline-none" />
          </label>
          <label className="sr-only" htmlFor="pricing-sort">Sort</label>
          <select id="pricing-sort" value={sort} onChange={(e) => setSort(e.target.value as Sort)} className="rounded-lg border border-line bg-surface px-2 py-1.5 text-sm">
            <option value="priority_score">Sort: {status === 'completed' ? 'latest completed' : 'priority'}</option>
            <option value="due_date">Sort: pricing due date</option>
            <option value="number">Sort: newest</option>
          </select>
        </div>
      </div>

      <ErrorBox error={error} />
      {isLoading && <Loading />}
      {data && data.items.length === 0 && (
        <EmptyState icon={<Inbox size={28} />} title={status === 'to_assign' ? 'Nothing to assign' : 'No pricings here'}>
          {whose !== 'all' ? 'Try "Everyone" to see the whole team\'s pricings.' : 'Contracts arrive here when their deal\'s triage is completed.'}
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
