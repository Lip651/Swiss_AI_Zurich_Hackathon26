import { ArrowLeft, CalendarClock, CheckCircle2, History, Pencil, Send, UserCheck } from 'lucide-react'
import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { useAssignPricing, usePricing, usePricingStep, useSetPricingDueDate, useSuggestions } from '../../api/pricingHooks'
import type { PricingDetail, PricingStep, PricingType } from '../../api/types'
import { Button, Card, EmptyState, ErrorBox, Field, inputClass, Loading, PageHeader } from '../../components/ui'
import { ActivityList, Countries, Deadline, PersonName, PriorityCard } from '../components'
import { useDealViewer } from '../context'
import { duration, extraLines, formatDate, PRICING_TYPE_LABEL, short, STATUS_STYLE, STRUCTURE_LABEL_SHORT } from '../labels'
import { CandidateList, PreviousLink } from '../pricing/assist'
import RepricingCard from '../pricing/RepricingCard'
import ScopeCard from '../pricing/ScopeCard'
import ContractChatCard from '../ContractChat'
import { contractLabel, scopeRefs } from '../contracts'
import { ActuaryLanes, PricingStatusPill } from '../pricing/components'

const TYPES: PricingType[] = ['roll_forward', 'standard', 'in_depth', 'summer_study']

const STEP_BUTTON: Record<PricingStep, { label: string; hint: string }> = {
  start: { label: 'Start pricing', hint: 'Marks you as "in preparation".' },
  hand_over: { label: 'Hand over to the reviewer', hint: 'The pricing goes in review; the reviewing actuary is notified.' },
  done: { label: 'Mark done', hint: 'For a reviewed pricing: you agree with the final pricing. It completes when both of you are done.' },
  review_done: { label: 'Mark review done', hint: 'You agree with the pricing. It completes when both of you are done.' },
}

function AssignCard({ p }: { p: PricingDetail }) {
  const { person } = useDealViewer()
  const assign = useAssignPricing()
  const [type, setType] = useState<PricingType>(p.pricing_type ?? p.suggested_type ?? 'standard')
  const [first, setFirst] = useState(p.first_actuary ?? '')
  const [reviewer, setReviewer] = useState(p.reviewer ?? '')
  const { data: firstRanking } = useSuggestions(p.id, person?.email)
  const firstPick = first || firstRanking?.first[0]?.email || ''
  const { data: reviewRanking } = useSuggestions(p.id, person?.email, firstPick, !!firstPick)
  const reviewers = (reviewRanking?.reviewer ?? []).filter((c) => c.email !== firstPick)
  const reviewerPick = reviewer && reviewer !== firstPick ? reviewer : reviewers[0]?.email ?? ''
  const reviewed = type !== 'roll_forward'
  const valid = !!firstPick && (!reviewed || (!!reviewerPick && reviewerPick !== firstPick))
  const [adjusting, setAdjusting] = useState(false)
  if (!person) return null
  if (p.first_actuary && !adjusting) {
    return (
      <Card title="Assignment" icon={<UserCheck size={15} />}>
        <div className="flex flex-col gap-3 text-sm">
          <p className="flex items-center gap-2 rounded-lg bg-emerald-50 px-3 py-2 font-medium text-emerald-800">
            <CheckCircle2 size={16} />Assigned
          </p>
          <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1">
            <dt className="text-muted">Pricing type</dt><dd>{p.pricing_type ? PRICING_TYPE_LABEL[p.pricing_type] : '–'}</dd>
            <dt className="text-muted">First actuary</dt><dd><PersonName email={p.first_actuary} you={person.email} /></dd>
            {p.reviewer && <><dt className="text-muted">Reviewing actuary</dt><dd><PersonName email={p.reviewer} you={person.email} /></dd></>}
          </dl>
          <Button variant="secondary" className="self-start" icon={<Pencil size={14} />} onClick={() => setAdjusting(true)}>
            Adjust assignment
          </Button>
        </div>
      </Card>
    )
  }
  return (
    <Card title={p.first_actuary ? 'Adjust assignment' : 'Assign'} icon={<UserCheck size={15} />}>
      <div className="flex flex-col gap-4 text-sm">
        <label className="flex flex-col gap-1">
          <span className="font-medium">Pricing type</span>
          <select value={type} onChange={(e) => setType(e.target.value as PricingType)} className={inputClass}>
            {TYPES.map((t) => <option key={t} value={t}>{PRICING_TYPE_LABEL[t]}{t === p.suggested_type ? ' (suggested)' : ''}</option>)}
          </select>
          <span className="text-xs text-muted">{firstRanking?.type_reason ?? 'New business in-depth, otherwise standard.'} A roll-forward needs no reviewer.</span>
        </label>
        <div className="flex flex-col gap-1.5">
          <span className="font-medium">First actuary</span>
          {firstRanking ? <CandidateList name="first" candidates={firstRanking.first} value={firstPick} onChange={setFirst} /> : <Loading label="Ranking actuaries…" />}
        </div>
        {reviewed && (
          <div className="flex flex-col gap-1.5">
            <span className="font-medium">Reviewing actuary</span>
            {reviewRanking ? <CandidateList name="reviewer" candidates={reviewers} value={reviewerPick} onChange={setReviewer} limit={3} /> : <Loading label="Ranking reviewers…" />}
          </div>
        )}
        <p className="text-[11px] text-muted">
          Ranked by experience with the line and the cedent's country, continuity on this contract, and availability.
          Suggestions only: you decide.{p.first_actuary && ' Changing a person resets their progress; new people are notified.'}
        </p>
        <ErrorBox error={assign.error} />
        <div className="flex flex-wrap gap-2">
          <Button disabled={!valid || assign.isPending} icon={<Send size={14} />}
            onClick={() => assign.mutate({ id: p.id, by: person.email, pricing_type: type, first_actuary: firstPick, reviewer: reviewed ? reviewerPick : null },
              { onSuccess: () => setAdjusting(false) })}>
            {p.first_actuary ? 'Save assignment' : 'Assign'}
          </Button>
          {p.first_actuary && <Button variant="ghost" disabled={assign.isPending} onClick={() => setAdjusting(false)}>Cancel</Button>}
        </div>
      </div>
    </Card>
  )
}

function LoopCard({ p }: { p: PricingDetail }) {
  const { person } = useDealViewer()
  const step = usePricingStep()
  const mySteps = p.allowed_actions.filter((a): a is PricingStep => a in STEP_BUTTON)
  return (
    <Card title="Progress">
      {!p.first_actuary ? <p className="text-sm text-muted">Waiting for the pricing lead to assign it.</p> : (
        <div className="flex flex-col gap-4">
          <ActuaryLanes pricing={p} you={person?.email} />
          {p.status === 'completed' && (
            <p className="rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800">
              Pricing completed {formatDate(p.completed_at)}{p.reviewer ? ': both actuaries agreed.' : '.'} The underwriter was notified.
            </p>
          )}
          {mySteps.length > 0 && person && (
            <div className="flex flex-col gap-2 border-t border-line pt-3">
              {mySteps.map((s) => (
                <div key={s} className="flex flex-wrap items-center gap-3">
                  <Button disabled={step.isPending} onClick={() => step.mutate({ id: p.id, by: person.email, step: s })}>{STEP_BUTTON[s].label}</Button>
                  <span className="text-xs text-muted">{STEP_BUTTON[s].hint}</span>
                </div>
              ))}
            </div>
          )}
          <ErrorBox error={step.error} />
          <p className="text-[11px] text-muted">Questions and corrections between the two actuaries go by email; the app keeps everyone in sync on the status.</p>
        </div>
      )}
    </Card>
  )
}

function DatesCard({ p }: { p: PricingDetail }) {
  const { person } = useDealViewer()
  const save = useSetPricingDueDate()
  const [due, setDue] = useState(p.due_date ?? '')
  const canEdit = p.allowed_actions.includes('due_date')
  return (
    <Card title="Dates" icon={<CalendarClock size={15} />}>
      <dl className="text-sm">
        <Field label="Pricing due"><Deadline date={p.due_date} /></Field>
        <Field label="Quote deadline"><Deadline date={p.quote_deadline} /></Field>
      </dl>
      <p className="mt-1 text-[11px] text-muted">Pricing due: when the underwriter needs the pricing, to study it before answering the client by the quote deadline.</p>
      {canEdit && person && (
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <label className="sr-only" htmlFor="due">Pricing due date</label>
          <input id="due" type="date" value={due} onChange={(e) => setDue(e.target.value)} className="rounded-lg border border-line bg-surface px-2 py-1 text-sm" />
          <Button variant="secondary" className="py-1 text-xs" disabled={!due || due === p.due_date || save.isPending}
            onClick={() => save.mutate({ id: p.id, by: person.email, due_date: due })}>Change due date</Button>
          <ErrorBox error={save.error} />
        </div>
      )}
    </Card>
  )
}

function HistoryCard({ p }: { p: PricingDetail }) {
  return (
    <Card title="Earlier pricings of this contract" icon={<History size={15} />}>
      {p.history.length === 0 && p.also_previous.length === 0 ? <p className="text-sm text-muted">None: this contract hasn't been priced before.</p> : (
        <table className="w-full text-left text-sm">
          <thead className="text-[11px] font-semibold tracking-wider text-muted uppercase">
            <tr><th className="py-1.5">UWY</th><th className="py-1.5">Type</th><th className="py-1.5">First actuary</th><th className="py-1.5">Reviewer</th><th className="py-1.5 text-right">First</th><th className="py-1.5 text-right">Review</th></tr>
          </thead>
          <tbody className="divide-y divide-line">
            {[...p.history, ...p.also_previous].map((h) => (
              <tr key={h.id}>
                <td className="py-1.5">{h.underwriting_year}{h.source === 'archive' && <span className="ml-1 text-[10px] text-muted">archive</span>}</td>
                <td className="py-1.5">{h.pricing_type ? PRICING_TYPE_LABEL[h.pricing_type] : '–'}</td>
                <td className="py-1.5"><PersonName email={h.first_actuary} /></td>
                <td className="py-1.5">{h.reviewer ? <PersonName email={h.reviewer} /> : '–'}</td>
                <td className="py-1.5 text-right tabular">{duration(h.first_hours)}</td>
                <td className="py-1.5 text-right tabular">{duration(h.review_hours)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <div className="mt-3 border-t border-line pt-2"><PreviousLink p={p} /></div>
      <p className="mt-2 text-[11px] text-muted">{p.expected_basis}. This feeds the complexity factor of the priority.</p>
    </Card>
  )
}

export default function PricingPage() {
  const { pricingId = '' } = useParams()
  const { person } = useDealViewer()
  const { data: p, isLoading, error } = usePricing(pricingId, person?.email)
  if (isLoading || !person) return <Loading />
  if (error || !p) {
    return (
      <EmptyState title="Pricing not found">
        It doesn't exist, or it isn't visible to {person.name}.
        <p className="mt-3"><Link to="/deals/pricing" className="text-accent hover:underline">Back to pricing</Link></p>
      </EmptyState>
    )
  }
  return (
    <div className="flex flex-col gap-5">
      <Link to="/deals/pricing" className="inline-flex items-center gap-1 text-sm text-muted hover:text-accent"><ArrowLeft size={14} />Pricing</Link>
      <PageHeader
        title={<>{p.cedent} · {p.programme} · {p.part ?? scopeRefs(p.scope).map((c) => contractLabel(c)).join(' + ')}</>}
        subtitle={<>P-{p.number} · {p.scope_label}{extraLines(p) && ` · ${extraLines(p)}`} · UWY {p.underwriting_year} · {p.pricing_type ? PRICING_TYPE_LABEL[p.pricing_type] : `suggested ${p.suggested_type ? PRICING_TYPE_LABEL[p.suggested_type].toLowerCase() : ''}`}
          {p.deal_id && <> · <Link to={`/deals/${p.deal_id}`} className="text-accent hover:underline">deal</Link>{p.deal_status && ` (${STATUS_STYLE[p.deal_status as keyof typeof STATUS_STYLE]?.[1].toLowerCase() ?? p.deal_status})`}</>}</>}
        actions={<span className="flex items-center gap-2">{p.round > 1 && <span className="rounded-full bg-violet-50 px-2 py-0.5 text-xs text-violet-700 ring-1 ring-violet-200">Round {p.round}</span>}<PricingStatusPill pricing={p} /></span>}
      />
      <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_380px]">
        <div className="flex min-w-0 flex-col gap-5">
          {p.round > 1 && p.repricing_reason && (
            <p className="rounded-xl border border-violet-200 bg-violet-50/60 px-4 py-2.5 text-sm">
              <b>Repricing (round {p.round})</b>, asked at referral: “{p.repricing_reason}”
              {p.status === 'repricing' && <span className="text-muted"> · waiting for the pricing lead to prioritise it</span>}
            </p>
          )}
          <LoopCard p={p} />
          <Card title="What is priced">
            <dl className="grid gap-x-8 md:grid-cols-2">
              <Field label="Cedent">{p.cedent}</Field>
              <Field label="Countries"><Countries codes={p.countries} /></Field>
              <Field label={p.scope.length > 1 ? `Contracts (${p.scope.length}, bundled)` : 'Contract'}>
                {p.scope.length ? scopeRefs(p.scope).map((c) => (
                  <span key={c.id} className="block">{contractLabel(c, p.scope.length > 1)} <span className="text-muted">· {c.program}{c.lines.length > 1 && ` · ${c.lines.join(' + ')}`}</span></span>
                )) : <>Layer {p.layer} · {STRUCTURE_LABEL_SHORT[p.structure]}</>}
              </Field>
              {p.part && <Field label="Part">{p.part} <span className="text-muted">· {p.lines.join(' + ')}</span></Field>}
              <Field label="At our share">Premium EUR {short(p.premium_share_eur)} · limit EUR {short(p.limit_share_eur)}</Field>
              <Field label="Business">{p.new_business ? 'New business' : 'Renewal'}</Field>
              <Field label="Underwriter"><PersonName email={p.underwriter} you={person.email} /></Field>
            </dl>
          </Card>
          {p.deal_id && <ContractChatCard dealId={p.deal_id} contracts={scopeRefs(p.scope)} />}
          <HistoryCard p={p} />
          <Card title="History"><ActivityList activity={p.activity} /></Card>
        </div>
        <aside className="flex flex-col gap-5">
          {p.allowed_actions.includes('reprioritise') && <RepricingCard key={`${p.id}-${p.round}`} p={p} />}
          {p.allowed_actions.includes('reshape') && <ScopeCard key={`${p.id}-${p.scope.length}-${p.part}`} p={p} />}
          {p.allowed_actions.includes('assign') && p.status !== 'repricing' && <AssignCard key={`${p.id}-${p.first_actuary}-${p.pricing_type}`} p={p} />}
          <DatesCard key={p.due_date ?? ''} p={p} />
          <PriorityCard score={p.priority_score} factors={p.priority_factors}
            note="Weighted rules (score × weight), set by the admin. The pricing due date weighs most. Orders the pricing lead's queue." />
        </aside>
      </div>
    </div>
  )
}
