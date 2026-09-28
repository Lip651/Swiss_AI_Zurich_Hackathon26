// On a ready-for-pricing deal: each contract's pricing, and the pricing due date the underwriter sets.
import { Calculator } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { usePricings, useSetDealPricingDueDate } from '../../api/pricingHooks'
import type { DealDetail } from '../../api/types'
import { Button, Card, ErrorBox } from '../../components/ui'
import { Deadline } from '../components'
import { useDealViewer } from '../context'
import { PRICING_TYPE_LABEL, STRUCTURE_LABEL_SHORT } from '../labels'
import { ActuaryCell, PricingStatusPill } from './components'

const PRICED: string[] = ['ready_for_pricing', 'referral', 'offer', 'written', 'signed', 'not_taken_up']

export default function DealPricingCard({ deal }: { deal: DealDetail }) {
  const { person } = useDealViewer()
  const { data } = usePricings(person && PRICED.includes(deal.status) ? { as_user: person.email, deal_id: deal.id } : undefined)
  const save = useSetDealPricingDueDate()
  const [due, setDue] = useState(deal.pricing_due_date ?? '')
  if (!PRICED.includes(deal.status) || !person) return null
  const canSetDue = deal.status === 'ready_for_pricing' && ((person.role === 'underwriter' && person.email === deal.underwriter) || person.role === 'admin' || person.is_pricing_lead)
  // A contract is priced when every pricing covering it (bundles and split parts included) is completed.
  const covering = (contractId: string) => data?.items.filter((p) => p.scope.some((s) => s.contract_id === contractId)) ?? []
  const isPriced = (contractId: string) => covering(contractId).length > 0 && covering(contractId).every((p) => p.status === 'completed')
  const done = deal.contracts.filter((c) => isPriced(c.id)).length
  return (
    <Card title={`Pricing (${done}/${deal.contracts.length} contracts priced)`} icon={<Calculator size={15} />}>
      <div className="flex flex-col gap-3 text-sm">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
          <span className="text-muted">Pricing due</span>
          <Deadline date={deal.pricing_due_date} />
          {canSetDue && (
            <span className="flex items-center gap-2">
              <label className="sr-only" htmlFor="deal-due">Pricing due date</label>
              <input id="deal-due" type="date" value={due} onChange={(e) => setDue(e.target.value)} className="rounded-lg border border-line bg-surface px-2 py-1 text-sm" />
              <Button variant="secondary" className="py-1 text-xs" disabled={!due || due === deal.pricing_due_date || save.isPending}
                onClick={() => save.mutate({ dealId: deal.id, by: person.email, due_date: due })}>Set for all contracts</Button>
            </span>
          )}
        </div>
        <ErrorBox error={save.error} />
        <ul className="flex flex-col divide-y divide-line">
          {[...deal.contracts].sort((x, y) => x.layer - y.layer).map((c) => {
            const pricings = covering(c.id)
            const priced = isPriced(c.id)
            return (
              <li key={c.id} className="flex flex-col gap-1.5 py-2">
                <p className="flex flex-wrap items-center gap-2 font-medium">
                  Layer {c.layer} · {STRUCTURE_LABEL_SHORT[c.structure]}
                  {(c.lines?.length ?? 0) > 1 && <span className="text-xs font-normal text-muted">{c.lines?.join(' + ')}</span>}
                  {priced && <span className="text-xs font-semibold text-emerald-700">priced</span>}
                  {pricings.length > 1 && <span className="text-xs font-normal text-muted">{pricings.length} pricings</span>}
                </p>
                {pricings.map((p) => (
                  <div key={p.id} className="flex flex-wrap items-center justify-between gap-2 pl-3">
                    <Link to={`/deals/pricing/${p.id}`} className="text-sm hover:text-accent">
                      P-{p.number}{p.part ? ` · ${p.part}` : ''}{p.scope.length > 1 ? ' · bundle with ' + p.scope.filter((s) => s.contract_id !== c.id).map((s) => `layer ${s.layer}`).join(', ') : ''}
                      <span className="ml-1 text-xs text-muted">{p.pricing_type ? PRICING_TYPE_LABEL[p.pricing_type] : 'not assigned yet'}</span>
                    </Link>
                    <ActuaryCell pricing={p} you={person.email} />
                    <PricingStatusPill pricing={p} />
                  </div>
                ))}
              </li>
            )
          })}
        </ul>
        <p className="text-[11px] text-muted">You're notified in the app when each contract's pricing is ready, and when the whole deal is priced.</p>
      </div>
    </Card>
  )
}
