// Deal dashboard: headline KPI tiles, single-hue bars for magnitudes (status, CUO decisions, criteria),
// and two small weekly trend lines (small multiples rather than two scales on one plot).
import { Table2 } from 'lucide-react'
import { useState } from 'react'
import { useDealInsights } from '../../api/dealHooks'
import type { CuoDecision, DealStatus } from '../../api/types'
import { HBars, LineChart } from '../../components/charts'
import { Card, ErrorBox, Loading, PageHeader, Pill } from '../../components/ui'
import { Kpi } from '../components'
import { useDealViewer } from '../context'
import { CATEGORY_LABEL, days, DECISION_LABEL, pct, STATUS_STYLE } from '../labels'
import PricingDashboard from '../pricing/PricingDashboard'

type Tab = 'triage' | 'pricing'

export default function DealDashboardPage() {
  const { role } = useDealViewer()
  const [picked, setTab] = useState<Tab | null>(null)  // null: the role's default (actuaries: pricing)
  const tab = picked ?? (role === 'actuary' ? 'pricing' : 'triage')
  return (
    <div className="flex flex-col gap-5">
      <div className="inline-flex self-start rounded-lg border border-line bg-surface p-0.5 shadow-card">
        {(['triage', 'pricing'] as const).map((t) => (
          <button key={t} type="button" onClick={() => setTab(t)}
            className={`rounded-md px-3 py-1.5 text-sm transition ${tab === t ? 'bg-ink text-white shadow-sm' : 'text-muted hover:text-ink'}`}>
            {t === 'triage' ? 'Triage' : 'Pricing'}
          </button>
        ))}
      </div>
      {tab === 'triage' ? <TriageDashboard /> : <PricingDashboard />}
    </div>
  )
}

function TriageDashboard() {
  const { person, role } = useDealViewer()
  const { data: k, isLoading, error } = useDealInsights(person?.email)
  const [table, setTable] = useState(false)
  // One scale for both small multiples, rounded up to an even number so the middle gridline is a whole deal count.
  const top = k ? Math.ceil(Math.max(2, ...k.weekly.flatMap((w) => [w.received, w.ready])) / 2) * 2 : 2

  return (
    <div className="flex flex-col gap-5">
      <PageHeader title="Dashboard"
        subtitle={role === 'underwriter' ? `Deals covering your country offices (${person?.countries.join(', ')}).` : 'Every deal in the module.'}
        actions={k?.includes_demo && <Pill className="bg-amber-50 text-amber-800 ring-1 ring-amber-200">Includes synthetic demo deals</Pill>} />
      <ErrorBox error={error} />
      {isLoading && <Loading />}
      {k && (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
            <Kpi label="Open deals" value={String(k.open)} how={`Before pricing, of ${k.total} deals in total`} />
            <Kpi label="Need triage" value={pct(k.triage_rate)} how={`Of the ${k.through_gate} deals through the gate`} />
            <Kpi label="Waiting for the CUO" value={String(k.waiting_for_cuo)} how={`${k.flagged} with the deadline before their meeting`} />
            <Kpi label="Time to ready" value={days(k.median_days_to_ready)}
              how={`Median, received to ready for pricing. With triage ${days(k.median_days_to_ready_with_triage)}, without ${days(k.median_days_to_ready_without_triage)}`} />
            <Kpi label="Time to CUO decision" value={days(k.median_days_to_decision)} how="Median, submitted to the gate to the CUO's decision" />
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            <Card title="Deals by status">
              <HBars labelWidth="10rem" rows={k.by_status.map((r) => ({ label: r.key === 'ready_for_pricing' ? 'Ready for pricing' : STATUS_STYLE[r.key as DealStatus][1], value: r.count }))} />
              <p className="mt-3 text-[11px] text-muted">In workflow order. "Ready for pricing" means triage completed.</p>
            </Card>
            <Card title="CUO decisions">
              <HBars labelWidth="12rem" rows={k.decisions.map((r) => ({ label: DECISION_LABEL[r.key as CuoDecision], value: r.count }))} />
              <p className="mt-3 text-[11px] text-muted">The latest decision on each deal the CUO triaged.</p>
            </Card>
          </div>

          <Card title="Gate criteria that fire most">
            {k.criteria.length === 0 ? <p className="text-sm text-muted">No deal has needed triage yet.</p> : (
              <HBars labelWidth="min(22rem, 45%)" rows={k.criteria.map((c) => ({ label: c.label, value: c.count, hint: `${CATEGORY_LABEL[c.category]} · ${c.label}: ${c.count} deals` }))} />
            )}
            <p className="mt-3 text-[11px] text-muted">Number of deals each criterion fired on (a deal counts once per criterion). Useful for tuning the rules.</p>
          </Card>

          <Card title="Weekly flow (last 8 weeks)" actions={
            <button type="button" onClick={() => setTable(!table)} className="inline-flex items-center gap-1 text-xs text-muted hover:text-ink">
              <Table2 size={13} />{table ? 'Show charts' : 'Show table'}
            </button>}>
            {table ? (
              <table className="w-full text-left text-sm">
                <thead className="text-[11px] font-semibold tracking-wider text-muted uppercase">
                  <tr><th className="py-1.5">Week starting</th><th className="py-1.5 text-right">Received</th><th className="py-1.5 text-right">Ready for pricing</th></tr>
                </thead>
                <tbody className="divide-y divide-line tabular">
                  {k.weekly.map((w) => <tr key={w.week}><td className="py-1.5">{w.start}</td><td className="py-1.5 text-right">{w.received}</td><td className="py-1.5 text-right">{w.ready}</td></tr>)}
                </tbody>
              </table>
            ) : (
              <div className="grid gap-6 md:grid-cols-2">
                <div>
                  <p className="mb-1 text-sm font-medium">Deals received</p>
                  <LineChart days={k.weekly.map((w) => w.start)} values={k.weekly.map((w) => w.received)} format={(v) => String(Math.round(v))} label="Deals received, week starting" maxY={top} />
                </div>
                <div>
                  <p className="mb-1 text-sm font-medium">Deals ready for pricing</p>
                  <LineChart days={k.weekly.map((w) => w.start)} values={k.weekly.map((w) => w.ready)} format={(v) => String(Math.round(v))} label="Ready for pricing, week starting"
                    maxY={top} />
                </div>
              </div>
            )}
            <p className="mt-2 text-[11px] text-muted">Both charts share the same scale, so they can be compared side by side.</p>
          </Card>
        </>
      )}
    </div>
  )
}
