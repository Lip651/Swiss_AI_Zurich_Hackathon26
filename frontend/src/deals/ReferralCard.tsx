// The referral phase on the deal page: why the CUO decides (or the underwriter alone), and the decision:
// complete (-> offer), repricing (chosen pricings back to pricing, same actuaries), decline, refer to the CUO.
import { CheckCircle2, Scale, ShieldAlert } from 'lucide-react'
import { useState } from 'react'
import { useDealAction } from '../api/dealHooks'
import { usePricings } from '../api/pricingHooks'
import type { DealDetail, DealReferralAction } from '../api/types'
import { Button, Card, ErrorBox, inputClass } from '../components/ui'
import { PersonName } from './components'
import { useDealViewer } from './context'
import { formatDate } from './labels'

type Action = DealReferralAction['action']

const OPTIONS: { value: Action; label: string; hint: string; cuo: boolean }[] = [
  { value: 'complete', label: 'Complete the referral', hint: 'The deal goes to the offer', cuo: true },
  { value: 'repricing', label: 'Ask for a repricing', hint: 'Chosen pricings go back to pricing, same actuaries; the lead re-prioritises them', cuo: true },
  { value: 'decline', label: 'Decline the deal', hint: 'Final: nothing else happens', cuo: true },
  { value: 'refer', label: 'Refer to the CUO', hint: 'Let the CUO decide instead', cuo: false },
]
const DECISION_TEXT = { completed: 'Completed', repricing: 'Repricing asked', declined: 'Declined' } as const

export default function ReferralCard({ deal }: { deal: DealDetail }) {
  const { person } = useDealViewer()
  const action = useDealAction()
  const [choice, setChoice] = useState<Action>('complete')
  const [notes, setNotes] = useState('')
  const [due, setDue] = useState('')
  const [picked, setPicked] = useState<string[] | null>(null)  // null = all pricings
  const deciding = deal.allowed_actions.includes('referral')
  const { data: pricings } = usePricings(person && deciding ? { as_user: person.email, deal_id: deal.id } : undefined)
  const r = deal.referral_result
  if (!r && !deal.referral_decision) return null
  const cuo = !!deal.referral_cuo
  const options = OPTIONS.filter((o) => cuo ? o.cuo : true)
  const needsNotes = choice !== 'complete'
  const chosen = picked ?? pricings?.items.map((p) => p.id) ?? []
  const valid = (!needsNotes || notes.trim()) && (choice !== 'repricing' || chosen.length > 0)

  return (
    <Card title={`Referral${deal.referral_round > 1 ? ` (round ${deal.referral_round})` : ''}`} icon={<Scale size={15} />}>
      <div className="flex flex-col gap-3 text-sm">
        {r && (
          <div className={`rounded-lg border px-3 py-2 ${cuo ? 'border-violet-200 bg-violet-50/60' : 'border-line bg-canvas/50'}`}>
            <p className="flex items-center gap-2 font-medium">
              {cuo ? <ShieldAlert size={15} className="text-violet-700" /> : <CheckCircle2 size={15} className="text-emerald-600" />}
              {cuo ? (deal.referral_voluntary && !r.cuo_required ? 'Referred to the CUO by the underwriter' : 'CUO referral required') : 'No CUO referral needed: the underwriter decides'}
            </p>
            {r.hits.map((h) => <p key={h.criterion + h.detail} className="mt-1 text-xs"><b>{h.label}</b>: {h.detail}</p>)}
            <p className="mt-1 text-[11px] text-muted">Referral gate, fixed rules version {r.rule_version} (placeholders until the real CUO referral criteria are set), {formatDate(r.evaluated_at)}.</p>
          </div>
        )}
        {deal.referral_decision && (
          <p className="text-xs text-muted">
            Last decision: <b className="text-ink">{DECISION_TEXT[deal.referral_decision]}</b> by <PersonName email={deal.referral_decided_by} />, {formatDate(deal.referral_decided_at)}
            {deal.referral_notes && <>: “{deal.referral_notes}”</>}
          </p>
        )}
        {deal.status === 'referral' && !deciding && (
          <p className="text-muted">Waiting for {cuo ? 'the CUO' : <PersonName email={deal.underwriter} />} to decide.</p>
        )}
        {deciding && person && (
          <div className="flex flex-col gap-2">
            {options.map((o) => (
              <label key={o.value} className={`flex cursor-pointer items-start gap-2 rounded-lg border px-3 py-2 ${choice === o.value ? 'border-accent bg-accent-soft/50' : 'border-line'}`}>
                <input type="radio" name="referral" checked={choice === o.value} onChange={() => setChoice(o.value)} className="mt-1 accent-[var(--color-accent)]" />
                <span><span className="font-medium">{o.label}</span><span className="block text-xs text-muted">{o.hint}</span></span>
              </label>
            ))}
            {choice === 'repricing' && (
              <div className="flex flex-col gap-1.5 rounded-lg border border-line bg-canvas/50 p-2.5">
                <span className="text-xs font-medium">Pricings to redo</span>
                {pricings?.items.map((p) => (
                  <label key={p.id} className="flex items-center gap-2 text-xs">
                    <input type="checkbox" checked={chosen.includes(p.id)} className="accent-[var(--color-accent)]"
                      onChange={(e) => setPicked(e.target.checked ? [...chosen, p.id] : chosen.filter((x) => x !== p.id))} />
                    P-{p.number} · {p.scope_label} <span className="text-muted">· <PersonName email={p.first_actuary} /></span>
                  </label>
                ))}
                <label className="mt-1 flex items-center gap-2 text-xs">
                  New pricing due date
                  <input type="date" value={due} onChange={(e) => setDue(e.target.value)} className="rounded border border-line bg-surface px-2 py-0.5" />
                </label>
              </div>
            )}
            <label className="flex flex-col gap-1">
              <span className="font-medium">Notes{needsNotes ? '' : ' (optional)'}</span>
              <textarea rows={3} value={notes} onChange={(e) => setNotes(e.target.value)} className={inputClass}
                placeholder={choice === 'repricing' ? 'What should change, e.g. rate too low on layer 1' : undefined} />
            </label>
            <ErrorBox error={action.error} />
            <Button disabled={!valid || action.isPending}
              onClick={() => action.mutate({ dealId: deal.id, action: 'referral', by: person.email, decision: choice, notes: notes || null,
                pricing_ids: choice === 'repricing' ? chosen : [], due_date: choice === 'repricing' && due ? due : null })}>
              {options.find((o) => o.value === choice)?.label}
            </Button>
          </div>
        )}
      </div>
    </Card>
  )
}
