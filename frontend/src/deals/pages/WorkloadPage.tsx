// Team workload: each underwriter's open deals by phase and their deadlines, the assistants' setups, and
// the actuaries' open pricings against capacity. Counts cover the whole team; deal names only the deals
// the viewer may see.
import { Calculator, ChevronDown, ChevronRight, ClipboardList, Users } from 'lucide-react'
import { Fragment, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useWorkload } from '../../api/teamHooks'
import type { UnderwriterLoad } from '../../api/types'
import { Avatar, LoadBar } from '../../components/people'
import { Card, ErrorBox, Loading, PageHeader, Pill } from '../../components/ui'
import { Countries, Deadline, DealStatusPill, PriorityMeter } from '../components'
import { useDealViewer } from '../context'

const PHASES: { key: keyof Pick<UnderwriterLoad, 'setup' | 'triage' | 'pricing' | 'referral' | 'offer'>; label: string; how: string }[] = [
  { key: 'setup', label: 'Setup', how: 'Received or in setup' },
  { key: 'triage', label: 'Gate decided', how: 'Triage required (with the CUO) or not required (the underwriter completes)' },
  { key: 'pricing', label: 'Pricing', how: 'Ready for pricing: with the actuaries' },
  { key: 'referral', label: 'Referral', how: 'Priced, waiting for the CUO or the underwriter' },
  { key: 'offer', label: 'Offer', how: 'Quote, FOTs or write' },
]

const Num = ({ n, tone = '' }: { n: number; tone?: string }) =>
  <span className={`font-mono text-sm tabular ${n ? tone || 'text-ink' : 'text-slate-300'}`}>{n}</span>

function UnderwriterRow({ u }: { u: UnderwriterLoad }) {
  const [open, setOpen] = useState(false)
  const navigate = useNavigate()
  return (
    <Fragment>
      <tr className="cursor-pointer align-middle transition hover:bg-accent-soft/40" onClick={() => setOpen(!open)} aria-expanded={open}>
        <td className="py-2.5 pr-3">
          <span className="flex items-center gap-2.5">
            {open ? <ChevronDown size={14} className="text-muted" /> : <ChevronRight size={14} className="text-muted" />}
            <Avatar name={u.name} email={u.email} size="sm" />
            <span className="min-w-0">
              <span className="block font-medium">{u.name}</span>
              <Countries codes={u.countries} />
            </span>
          </span>
        </td>
        {PHASES.map((p) => <td key={p.key} className="px-3 py-2.5 text-center"><Num n={u[p.key]} /></td>)}
        <td className="px-3 py-2.5 text-center"><span className="font-mono text-sm font-semibold tabular">{u.active}</span></td>
        <td className="px-3 py-2.5 text-center"><Num n={u.due_7d} tone="text-orange-700 font-semibold" /></td>
        <td className="px-3 py-2.5 text-center"><Num n={u.overdue} tone="text-red-700 font-semibold" /></td>
        <td className="px-3 py-2.5 text-center"><Num n={u.flagged} tone="text-red-700 font-semibold" /></td>
        <td className="px-3 py-2.5"><Deadline date={u.next_deadline} /></td>
      </tr>
      {open && (
        <tr>
          <td colSpan={11} className="bg-canvas/60 px-3 py-2">
            {u.deals.length === 0 ? <p className="py-2 text-sm text-muted">{u.active ? "None of these deals is visible to you (another country office)." : 'No open deals.'}</p> : (
              <table className="w-full text-left text-sm">
                <tbody className="divide-y divide-line">
                  {u.deals.map((d) => (
                    <tr key={d.id} className="cursor-pointer hover:bg-surface" onClick={() => navigate(`/deals/${d.id}`)}>
                      <td className="py-2 pr-3 text-xs text-muted">#{d.number}</td>
                      <td className="px-3 py-2 font-medium">{d.cedent} · {d.name}</td>
                      <td className="px-3 py-2"><DealStatusPill deal={{ status: d.status, cuo_decision: null, referral_cuo: null }} /></td>
                      <td className="px-3 py-2"><Deadline date={d.deadline} /></td>
                      <td className="px-3 py-2"><PriorityMeter score={d.priority_score} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </td>
        </tr>
      )}
    </Fragment>
  )
}

export default function WorkloadPage() {
  const { person } = useDealViewer()
  const { data, error, isLoading } = useWorkload(person?.email)
  if (isLoading || !person) return <Loading />
  const total = (k: keyof UnderwriterLoad) => (data?.underwriters ?? []).reduce((s, u) => s + (u[k] as number), 0)
  return (
    <div className="flex flex-col gap-5">
      <PageHeader title="Team workload"
        subtitle="Who has what on their plate. Counts cover the whole team; you see the names of the deals you may open. The deadline is the FOT deadline at the offer, else the quote deadline." />
      <ErrorBox error={error} />
      {data && (
        <>
          <div className="flex flex-wrap gap-2 text-sm">
            <Pill className="bg-surface ring-1 ring-line">{total('active')} active deals</Pill>
            <Pill className="bg-orange-50 text-orange-700 ring-1 ring-orange-200">{total('due_7d')} due within 7 days</Pill>
            <Pill className="bg-red-50 text-red-700 ring-1 ring-red-200">{total('overdue')} overdue</Pill>
            <Pill className="bg-red-50 text-red-700 ring-1 ring-red-200">{total('flagged')} deadline before the triage meeting</Pill>
          </div>
          <Card title="Underwriters" icon={<Users size={15} />} padded={false}>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[900px] text-left text-sm">
                <thead className="text-[11px] font-semibold tracking-wider text-muted uppercase">
                  <tr className="border-b border-line">
                    <th className="py-2 pr-3 pl-4">Underwriter</th>
                    {PHASES.map((p) => <th key={p.key} className="px-3 py-2 text-center" title={p.how}>{p.label}</th>)}
                    <th className="px-3 py-2 text-center">Active</th>
                    <th className="px-3 py-2 text-center" title="Deadline within the next 7 days">Due 7 d</th>
                    <th className="px-3 py-2 text-center">Overdue</th>
                    <th className="px-3 py-2 text-center" title="Deadline before the deal's triage meeting">Flagged</th>
                    <th className="px-3 py-2">Next deadline</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line [&>tr>td:first-child]:pl-4">
                  {data.underwriters.map((u) => <UnderwriterRow key={u.email} u={u} />)}
                </tbody>
              </table>
            </div>
          </Card>
          <div className="grid gap-5 lg:grid-cols-2">
            <Card title="Pricing actuaries" icon={<Calculator size={15} />}>
              <table className="w-full text-left text-sm">
                <thead className="text-[11px] font-semibold tracking-wider text-muted uppercase">
                  <tr><th className="py-2 pr-3">Actuary</th><th className="px-3 py-2 text-center">First</th><th className="px-3 py-2 text-center">Reviews</th><th className="px-3 py-2">Load</th><th className="px-3 py-2 text-center" title="Completed as first actuary in the last 30 days">Done 30 d</th></tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {data.actuaries.map((a) => (
                    <tr key={a.email}>
                      <td className="py-2 pr-3">
                        <span className="flex items-center gap-2"><Avatar name={a.name} email={a.email} size="xs" />{a.name}
                          {a.is_pricing_lead && <Pill className="bg-ai-soft text-ai">Lead</Pill>}</span>
                      </td>
                      <td className="px-3 py-2 text-center"><Num n={a.open_first} /></td>
                      <td className="px-3 py-2 text-center"><Num n={a.open_review} /></td>
                      <td className="px-3 py-2" title="(first + half the reviews) against capacity">
                        <LoadBar open={Math.round((a.open_first + 0.5 * a.open_review) * 10) / 10} capacity={a.capacity} />
                      </td>
                      <td className="px-3 py-2 text-center"><Num n={a.completed_30d} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Card>
            <Card title="Underwriting assistants" icon={<ClipboardList size={15} />}>
              <table className="w-full text-left text-sm">
                <thead className="text-[11px] font-semibold tracking-wider text-muted uppercase">
                  <tr><th className="py-2 pr-3">Assistant</th><th className="px-3 py-2 text-center" title="Deals they created still received or in setup">In setup</th><th className="px-3 py-2 text-center">Created 30 d</th></tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {data.assistants.map((a) => (
                    <tr key={a.email}>
                      <td className="py-2 pr-3"><span className="flex items-center gap-2"><Avatar name={a.name} email={a.email} size="xs" />{a.name}</span></td>
                      <td className="px-3 py-2 text-center"><Num n={a.in_setup} /></td>
                      <td className="px-3 py-2 text-center"><Num n={a.created_30d} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Card>
          </div>
        </>
      )}
    </div>
  )
}
