// Pricing dashboard: KPI tiles, single-hue bars (workload, time per type), and two monthly small
// multiples (completed, on-time rate): different units, so two charts rather than two scales on one.
import { Table2 } from 'lucide-react'
import { useState } from 'react'
import { usePricingInsights } from '../../api/pricingHooks'
import { HBars, Legend, StackedColumns } from '../../components/charts'
import { SERIES } from '../../components/styles'
import { Card, ErrorBox, Loading, PageHeader, Pill } from '../../components/ui'
import { Kpi } from '../components'
import { useDealViewer } from '../context'
import { duration, pct, PRICING_TYPE_LABEL } from '../labels'

export default function PricingDashboard() {
  const { person, role } = useDealViewer()
  const { data: k, isLoading, error } = usePricingInsights(person?.email)
  const [table, setTable] = useState(false)
  const months = k?.monthly.map((m) => m.start) ?? []

  return (
    <div className="flex flex-col gap-5">
      <PageHeader title="Pricing dashboard"
        subtitle={role === 'underwriter' ? `Pricings of deals covering your country offices (${person?.countries.join(', ')}).` : 'Every pricing.'}
        actions={k?.includes_demo && <Pill className="bg-amber-50 text-amber-800 ring-1 ring-amber-200">Includes synthetic demo pricings</Pill>} />
      <ErrorBox error={error} />
      {isLoading && <Loading />}
      {k && (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
            <Kpi label="Open pricings" value={String(k.open_total)} how={`${k.to_assign} to assign, ${k.in_progress} assigned or in progress`} />
            <Kpi label="Past due date" value={String(k.overdue)} how="Open pricings past their pricing due date" />
            <Kpi label="In review" value={String(k.in_review)} how="Handed over to the reviewer, review not done yet" />
            <Kpi label="On time" value={pct(k.on_time_rate)} how={`Completed by the pricing due date, last 12 months (${k.on_time} on time, ${k.late} late)`} />
            <Kpi label="Time to complete" value={duration(k.median_hours_to_complete)} how={`Median, assigned to completed, waiting time included (${k.completed_12m} pricings, last 12 months)`} />
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            <Card title="Workload per actuary">
              <HBars labelWidth="10rem" format={(v) => `${v}%`}
                rows={k.workload.map((a) => ({
                  label: `${a.name}${a.is_pricing_lead ? ' (lead)' : ''}`, value: Math.round(a.load * 100),
                  hint: `${a.name}: ${a.open_first} pricings + ${a.open_review} reviews open, capacity ${a.capacity}`,
                }))} />
              <p className="mt-3 text-[11px] text-muted">Open pricings count fully, open reviews half, against each actuary's capacity. 100% = full.</p>
            </Card>
            <Card title="Median time per pricing type">
              <HBars labelWidth="8rem" format={duration}
                rows={k.by_type.filter((t) => t.median_total_hours != null).map((t) => ({
                  label: PRICING_TYPE_LABEL[t.pricing_type], value: t.median_total_hours ?? 0,
                  hint: `${PRICING_TYPE_LABEL[t.pricing_type]}: first actuary ${duration(t.median_first_hours)}, review ${duration(t.median_review_hours)} (${t.count} pricings)`,
                }))} />
              <p className="mt-3 text-[11px] text-muted">First actuary started to pricing completed, last 3 years including the archive. Hover a bar for the first-actuary / review split.</p>
            </Card>
          </div>

          <Card title="Monthly (last 12 months)" actions={
            <button type="button" onClick={() => setTable(!table)} className="inline-flex items-center gap-1 text-xs text-muted hover:text-ink">
              <Table2 size={13} />{table ? 'Show charts' : 'Show table'}
            </button>}>
            {table ? (
              <table className="w-full text-left text-sm">
                <thead className="text-[11px] font-semibold tracking-wider text-muted uppercase">
                  <tr><th className="py-1.5">Month</th><th className="py-1.5 text-right">Completed</th><th className="py-1.5 text-right">On time</th><th className="py-1.5 text-right">Late</th><th className="py-1.5 text-right">On-time rate</th></tr>
                </thead>
                <tbody className="divide-y divide-line tabular">
                  {k.monthly.map((m) => (
                    <tr key={m.month}><td className="py-1.5">{m.month}</td><td className="py-1.5 text-right">{m.completed}</td><td className="py-1.5 text-right">{m.on_time}</td>
                      <td className="py-1.5 text-right">{m.late}</td><td className="py-1.5 text-right">{pct(m.on_time_rate)}</td></tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <div className="flex flex-col gap-2">
                <Legend items={[{ label: 'Completed on time', color: SERIES[0] }, { label: 'Completed late', color: SERIES[1] }]} />
                <StackedColumns days={months} label="Pricings completed per month, on time and late" unit="pricings"
                  series={[
                    { label: 'on time', color: SERIES[0], values: k.monthly.map((m) => m.on_time) },
                    { label: 'late', color: SERIES[1], values: k.monthly.map((m) => m.late) },
                  ]} />
              </div>
            )}
            <p className="mt-2 text-[11px] text-muted">On time = completed by the pricing due date. Pricing is seasonal: most treaties renew on 1 January.</p>
          </Card>
        </>
      )}
    </div>
  )
}
