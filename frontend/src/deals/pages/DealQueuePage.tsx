import { FilePlus2, Inbox, Search } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useDeals } from '../../api/dealHooks'
import type { DealListParams, DealRole, DealView } from '../../api/types'
import { Button, EmptyState, ErrorBox, Loading, PageHeader } from '../../components/ui'
import { Countries, Deadline, DealStatusPill, MeetingLine, PersonName, PriorityMeter } from '../components'
import { useDealViewer } from '../context'
import { short } from '../labels'
import { cedentsLabel } from '../contracts'

type Sort = NonNullable<DealListParams['sort']>

const TABS: Record<DealRole, { view: DealView; label: string; hint: string }[]> = {
  assistant: [
    { view: 'action', label: 'To do', hint: 'Deals received or in setup (enter the submission, pick the underwriter), and signed / not taken up deals to register in SAP.' },
    { view: 'mine', label: 'Created by me', hint: 'Deals you created, at any stage.' },
    { view: 'all', label: 'All deals', hint: 'Every open deal, for the whole pool of underwriters.' },
  ],
  underwriter: [
    { view: 'action', label: 'My to-do', hint: 'Your deals waiting for you: setup, deals without triage, referrals without the CUO, offers (quote, FOTs, write), the cedent\'s answers and SAP.' },
    { view: 'mine', label: 'My deals', hint: 'Every deal you own, at any stage.' },
    { view: 'all', label: 'My offices', hint: "Deals covering your countries, including your colleagues' deals (read-only). Declined, rejected and SAP-registered deals are under Show closed." },
  ],
  cuo: [
    { view: 'action', label: 'Triage & referral', hint: 'Deals waiting for you: triage (the gate sent them) and CUO referrals (every pricing ready), highest priority first.' },
    { view: 'mine', label: 'Decided by me', hint: 'Deals you have decided on.' },
    { view: 'all', label: 'All deals', hint: 'Every open deal.' },
  ],
  actuary: [
    { view: 'action', label: 'Ready for pricing', hint: 'Deals whose triage is completed: their contracts are in the pricing section.' },
    { view: 'all', label: 'All deals', hint: 'Every open deal.' },
  ],
  admin: [
    { view: 'action', label: 'Open deals', hint: 'Every deal before pricing, and deals in referral.' },
    { view: 'all', label: 'All deals', hint: 'Every deal.' },
  ],
}

function TabCount({ view, asUser }: { view: DealView; asUser: string }) {
  const { data } = useDeals({ as_user: asUser, view, limit: 1 })
  if (data?.total === undefined) return null
  return <span className={`ml-1.5 rounded-full px-1.5 text-[11px] tabular ${view === 'action' && data.total ? 'bg-red-500 text-white' : 'bg-black/5'}`}>{data.total}</span>
}

export default function DealQueuePage() {
  const { person, role } = useDealViewer()
  const navigate = useNavigate()
  const tabs = TABS[role]
  const [picked, setView] = useState<DealView>('action')
  const view = tabs.some((t) => t.view === picked) ? picked : tabs[0].view  // switching persona can hide a tab
  const [sort, setSort] = useState<Sort>('priority_score')
  const [q, setQ] = useState('')
  const [showClosed, setShowClosed] = useState(false)
  const { data, isLoading, error } = useDeals(person && {
    as_user: person.email, view, sort, q: q || undefined, include_closed: showClosed, limit: 300,
  })

  return (
    <div className="flex flex-col gap-5">
      <PageHeader title="Deals" subtitle={tabs.find((t) => t.view === view)?.hint}
        actions={(role === 'assistant' || role === 'admin') && <Button variant="secondary" icon={<FilePlus2 size={15} />} onClick={() => navigate('/deals/new')}>New deal</Button>} />

      <div className="flex flex-wrap items-center gap-3">
        <div className="inline-flex max-w-full overflow-x-auto rounded-lg border border-line bg-surface p-0.5 shadow-card">
          {tabs.map((t) => (
            <button key={t.view} type="button" onClick={() => setView(t.view)}
              className={`rounded-md px-3 py-1.5 text-sm whitespace-nowrap transition ${view === t.view ? 'bg-ink text-white shadow-sm' : 'text-muted hover:text-ink'}`}>
              {t.label}
              {person && <TabCount view={t.view} asUser={person.email} />}
            </button>
          ))}
        </div>
        <div className="ml-auto flex flex-wrap items-center gap-2">
          <label className="relative" htmlFor="deal-search">
            <span className="sr-only">Search</span>
            <Search size={15} className="pointer-events-none absolute top-2.5 left-2.5 text-muted" />
            <input id="deal-search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search deal or cedent"
              className="w-52 rounded-lg border border-line bg-surface py-1.5 pr-3 pl-8 text-sm focus:border-accent focus:outline-none" />
          </label>
          {view !== 'mine' && (
            <label className="flex items-center gap-1.5 text-sm text-muted" htmlFor="deal-closed">
              <input id="deal-closed" type="checkbox" checked={showClosed} onChange={(e) => setShowClosed(e.target.checked)} className="accent-[var(--color-accent)]" />
              Show closed
            </label>
          )}
          <label className="sr-only" htmlFor="deal-sort">Sort</label>
          <select id="deal-sort" value={sort} onChange={(e) => setSort(e.target.value as Sort)} className="rounded-lg border border-line bg-surface px-2 py-1.5 text-sm">
            <option value="priority_score">Sort: priority</option>
            <option value="quote_deadline">Sort: quote deadline</option>
            <option value="number">Sort: newest</option>
          </select>
        </div>
      </div>

      <ErrorBox error={error} />
      {isLoading && <Loading />}
      {data && data.items.length === 0 && (
        <EmptyState icon={<Inbox size={28} />} title={view === 'action' ? 'Nothing waiting for you' : 'No deals here'}>
          {role === 'assistant' ? 'Create a deal to start a submission setup.' : 'Deals show up here as they move through the workflow.'}
        </EmptyState>
      )}
      {data && data.items.length > 0 && (
        <div className="overflow-hidden rounded-xl border border-line bg-surface shadow-card">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[1000px] text-left text-sm">
              <thead className="border-b border-line bg-canvas/60 text-[11px] font-semibold tracking-wider text-muted uppercase">
                <tr>
                  <th className="py-2.5 pr-3 pl-5">Priority</th>
                  <th className="px-3 py-2.5">Deal</th>
                  <th className="px-3 py-2.5">Countries</th>
                  <th className="px-3 py-2.5">Quote deadline</th>
                  <th className="px-3 py-2.5 text-right">Premium @ share</th>
                  <th className="px-3 py-2.5">Underwriter</th>
                  <th className="px-3 py-2.5">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {data.items.map((d) => (
                  <tr key={d.id} className="group cursor-pointer transition hover:bg-accent-soft/40" onClick={() => navigate(`/deals/${d.id}`)}>
                    <td className="py-3 pr-3 pl-5 whitespace-nowrap"><PriorityMeter score={d.priority_score} /></td>
                    <td className="max-w-md px-3 py-3">
                      <p className="font-medium text-ink group-hover:text-accent">{cedentsLabel(d) || 'Cedent not entered yet'} · {d.name}</p>
                      <p className="mt-0.5 font-mono text-[11px] text-muted">
                        #{d.number} · UWY {d.underwriting_year ?? '–'} · {d.lines.join(' + ') || 'no line yet'} · {d.program_count > 1 ? `${d.program_count} programs · ` : ''}{d.contract_count} contract{d.contract_count === 1 ? '' : 's'}
                        {!d.new_business && ' · renewal'}{d.source === 'demo' && ' · demo'}
                      </p>
                    </td>
                    <td className="px-3 py-3"><Countries codes={d.countries} /></td>
                    <td className="px-3 py-3"><Deadline date={d.quote_deadline} /></td>
                    <td className="px-3 py-3 text-right font-mono text-xs tabular">{d.contract_count ? `EUR ${short(d.premium_share_eur)}` : '–'}</td>
                    <td className="px-3 py-3 text-xs"><PersonName email={d.underwriter} you={person?.email} /></td>
                    <td className="px-3 py-3"><span className="flex flex-col items-start gap-1"><DealStatusPill deal={d} /><MeetingLine deal={d} />
                      {d.status === 'ready_for_pricing' && d.pricings_total > 0 && (
                        <span className="text-[11px] text-muted">Pricing: {d.pricings_done} of {d.pricings_total} done</span>
                      )}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="border-t border-line px-5 py-2 text-xs text-muted">{data.total} deals</p>
        </div>
      )}
    </div>
  )
}
