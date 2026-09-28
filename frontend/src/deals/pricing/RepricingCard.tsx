// A repricing asked at referral: the lead places it among the other pricings (boost) and releases it
// to the same two actuaries.
import { RotateCcw } from 'lucide-react'
import { useState } from 'react'
import { useReprioritise } from '../../api/pricingHooks'
import type { Boost, PricingDetail } from '../../api/types'
import { Button, Card, ErrorBox } from '../../components/ui'
import { PersonName } from '../components'
import { useDealViewer } from '../context'

const BOOSTS: { value: Boost; label: string; hint: string }[] = [
  { value: 'urgent', label: 'Urgent', hint: '+0.25 priority: ahead of most other pricings' },
  { value: 'normal', label: 'Normal', hint: 'The formula alone (new due date, complexity…)' },
  { value: 'low', label: 'Low', hint: '−0.15 priority' },
]

export default function RepricingCard({ p }: { p: PricingDetail }) {
  const { person } = useDealViewer()
  const save = useReprioritise()
  const [boost, setBoost] = useState<Boost>('urgent')
  const [due, setDue] = useState(p.due_date ?? '')
  if (!person) return null
  return (
    <Card title={`Repricing, round ${p.round}`} icon={<RotateCcw size={15} />}>
      <div className="flex flex-col gap-3 text-sm">
        <p className="rounded-lg bg-violet-50 px-3 py-2 text-xs text-violet-900">“{p.repricing_reason}”</p>
        <p className="text-xs text-muted">Same people: <PersonName email={p.first_actuary} />{p.reviewer && <> and <PersonName email={p.reviewer} /></>}. Place it among the other pricings, then release it: both are notified.</p>
        <div className="flex flex-col gap-1.5">
          {BOOSTS.map((b) => (
            <label key={b.value} className={`flex cursor-pointer items-start gap-2 rounded-lg border px-3 py-2 ${boost === b.value ? 'border-accent bg-accent-soft/50' : 'border-line'}`}>
              <input type="radio" name="boost" checked={boost === b.value} onChange={() => setBoost(b.value)} className="mt-1 accent-[var(--color-accent)]" />
              <span><span className="font-medium">{b.label}</span><span className="block text-xs text-muted">{b.hint}</span></span>
            </label>
          ))}
        </div>
        <label className="flex items-center gap-2 text-xs">
          Pricing due date
          <input type="date" value={due} onChange={(e) => setDue(e.target.value)} className="rounded border border-line bg-surface px-2 py-1" />
        </label>
        <ErrorBox error={save.error} />
        <Button disabled={save.isPending} onClick={() => save.mutate({ id: p.id, by: person.email, boost, due_date: due && due !== p.due_date ? due : null })}>
          Release to the actuaries
        </Button>
      </div>
    </Card>
  )
}
