// Pricing display pieces: status pill and the two actuaries' progress lanes.
import { Check, Circle, CircleDot } from 'lucide-react'
import type { Pricing } from '../../api/types'
import { Pill } from '../../components/ui'
import { PersonName } from '../components'
import { FIRST_STATUS_LABEL, PRICING_STATUS_STYLE, REVIEW_STATUS_LABEL } from '../labels'

export function PricingStatusPill({ pricing }: { pricing: Pick<Pricing, 'status' | 'overdue'> }) {
  const [style, label] = PRICING_STATUS_STYLE[pricing.status]
  return (
    <span className="inline-flex flex-col items-start gap-1">
      <Pill className={style}>{label}</Pill>
      {pricing.overdue && <span className="text-[11px] font-semibold text-red-700">past the pricing due date</span>}
    </span>
  )
}

const FIRST_STEPS = ['in_preparation', 'handed_over', 'done'] as const  // "not started" = none of them reached yet
const REVIEW_STEPS = ['waiting', 'in_review', 'done'] as const

function Lane({ title, email, steps, current, labels, you }: {
  title: string
  email: string | null
  steps: readonly string[]
  current: string
  labels: Record<string, string>
  you?: string
}) {
  const at = steps.indexOf(current)
  return (
    <div className="flex flex-col gap-2">
      <p className="text-xs text-muted">{title}: <span className="font-medium text-ink"><PersonName email={email} you={you} /></span></p>
      <ol className="flex flex-wrap items-center gap-1.5">
        {steps.map((s, i) => (
          <li key={s} className="flex items-center gap-1.5">
            <span className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs ${i < at ? 'bg-emerald-50 text-emerald-700' : i === at ? (s === 'done' ? 'bg-emerald-600 text-white' : 'bg-accent text-white') : 'bg-canvas text-muted'}`}>
              {i < at || (s === 'done' && i === at) ? <Check size={11} /> : i === at ? <CircleDot size={11} /> : <Circle size={11} />}
              {labels[s]}
            </span>
            {i < steps.length - 1 && <span className="h-px w-3 bg-line" />}
          </li>
        ))}
      </ol>
    </div>
  )
}

/** The reviewer's status in words: "waiting" means something else before and after the hand-over. */
function reviewLabels(pricing: Pricing): Record<string, string> {
  const handedOver = pricing.first_status === 'handed_over' || pricing.first_status === 'done'
  return { ...REVIEW_STATUS_LABEL, waiting: handedOver ? 'Ready to review' : REVIEW_STATUS_LABEL.waiting }
}

/** Where each actuary stands. Roll-forwards have no reviewer lane. */
export function ActuaryLanes({ pricing, you }: { pricing: Pricing; you?: string }) {
  const firstSteps = pricing.reviewer ? FIRST_STEPS : FIRST_STEPS.filter((s) => s !== 'handed_over')
  return (
    <div className="flex flex-col gap-4">
      <Lane title="First actuary" email={pricing.first_actuary} steps={firstSteps} current={pricing.first_status} labels={FIRST_STATUS_LABEL} you={you} />
      {pricing.reviewer && pricing.review_status && (
        <Lane title="Reviewing actuary" email={pricing.reviewer} steps={REVIEW_STEPS} current={pricing.review_status} labels={reviewLabels(pricing)} you={you} />
      )}
    </div>
  )
}

/** Compact "who / where" for tables. */
export function ActuaryCell({ pricing, you }: { pricing: Pricing; you?: string }) {
  if (!pricing.first_actuary) return <span className="text-muted">–</span>
  return (
    <span className="flex flex-col text-xs">
      <span><PersonName email={pricing.first_actuary} you={you} /> <span className="text-muted">· {FIRST_STATUS_LABEL[pricing.first_status].toLowerCase()}</span></span>
      {pricing.reviewer && pricing.review_status && (
        <span className="text-muted">review: <PersonName email={pricing.reviewer} you={you} /> · {reviewLabels(pricing)[pricing.review_status].toLowerCase()}</span>
      )}
    </span>
  )
}
