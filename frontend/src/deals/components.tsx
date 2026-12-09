// Display pieces shared by the deal screens.
import { AlertTriangle, CalendarClock, CheckCircle2, Gauge, ShieldAlert, ShieldCheck } from 'lucide-react'
import { useState } from 'react'
import { useBookAdhoc, useDealPeople, useDealReference } from '../api/dealHooks'
import type { Deal, DealActivity, DealDetail, GateResult, PriorityFactor } from '../api/types'
import { Button, Card, ErrorBox, Pill } from '../components/ui'
import { useDealViewer } from './context'
import { CATEGORY_LABEL, DECISION_LABEL, daysUntil, formatDate, formatMeeting, isSentBack, SENT_BACK_STYLE, STATUS_STYLE, toDeskInput } from './labels'

export function DealStatusPill({ deal }: { deal: Pick<Deal, 'status' | 'cuo_decision' | 'referral_cuo'> }) {
  const sentBack = isSentBack(deal)
  const [style, base] = sentBack ? [SENT_BACK_STYLE, 'Sent back for rework'] : STATUS_STYLE[deal.status]
  const label = deal.status === 'referral' ? `Referral · ${deal.referral_cuo ? 'CUO' : 'underwriter'}` : base
  return (
    <span className="inline-flex flex-col items-start gap-1">
      <Pill className={style}>{label}</Pill>
      {deal.cuo_decision && deal.status !== 'triage_rejected' && !sentBack && (
        <span className="text-[11px] text-muted">CUO: {DECISION_LABEL[deal.cuo_decision].toLowerCase()}</span>
      )}
    </span>
  )
}

export function PriorityMeter({ score }: { score: number | null | undefined }) {
  if (score == null) return <span className="text-muted">–</span>
  const tone = score >= 0.7 ? 'bg-red-500' : score >= 0.45 ? 'bg-amber-400' : 'bg-sky-400'
  return (
    <span className="inline-flex items-center gap-2" title={`Priority ${score.toFixed(3)} (0-1)`}>
      <span className="inline-block h-1.5 w-14 overflow-hidden rounded bg-slate-200">
        <span className={`block h-1.5 rounded ${tone}`} style={{ width: `${Math.round(score * 100)}%` }} />
      </span>
      <span className="font-mono text-xs tabular">{score.toFixed(2)}</span>
    </span>
  )
}

export function Countries({ codes }: { codes: string[] }) {
  const { data: reference } = useDealReference()
  const names = new Map(reference?.countries.map((c) => [c.code, c.name]))
  if (!codes.length) return <span className="text-muted">–</span>
  return (
    <span className="flex flex-wrap gap-1">
      {codes.map((c) => (
        <span key={c} title={names.get(c as never) ?? c} className="rounded bg-canvas px-1.5 py-0.5 font-mono text-[11px] ring-1 ring-line">{c}</span>
      ))}
    </span>
  )
}

export function Deadline({ date }: { date: string | null | undefined }) {
  if (!date) return <span className="text-muted">–</span>
  const days = daysUntil(date)
  const tone = days < 0 ? 'text-red-700 font-semibold' : days <= 7 ? 'text-orange-700 font-medium' : 'text-muted'
  return (
    <span className="flex flex-col text-xs">
      <span>{formatDate(date)}</span>
      <span className={tone}>{days < 0 ? `${-days} d overdue` : days === 0 ? 'today' : `in ${days} d`}</span>
    </span>
  )
}

/** A person's name from the deal roster, or their email's local part. */
export function PersonName({ email, you }: { email: string | null | undefined; you?: string }) {
  const { data: people } = useDealPeople()
  if (!email) return <span className="text-muted">–</span>
  if (email === you) return <span className="font-medium">You</span>
  return <span>{people?.find((p) => p.email === email)?.name ?? email.split('@')[0]}</span>
}

export function GateCard({ result, preview }: { result: GateResult | null | undefined; preview: GateResult | null | undefined }) {
  const shown = result ?? preview
  const isPreview = !result
  return (
    <Card title={isPreview ? 'Gate preview' : 'Gate result'} icon={shown?.triage_required ? <ShieldAlert size={15} /> : <ShieldCheck size={15} />}>
      {!shown ? <p className="text-sm text-muted">The gate runs when the underwriter submits the setup.</p> : (
        <div className="flex flex-col gap-3 text-sm">
          <p className={`flex items-center gap-2 font-medium ${shown.triage_required ? 'text-orange-700' : 'text-emerald-700'}`}>
            {shown.triage_required ? <ShieldAlert size={16} /> : <CheckCircle2 size={16} />}
            {isPreview
              ? shown.triage_required ? 'With the current setup, triage would be required' : 'With the current setup, no triage would be needed'
              : shown.triage_required ? 'Triage required' : 'Triage not required'}
          </p>
          {shown.hits.length > 0 && (
            <ul className="flex flex-col gap-2">
              {shown.hits.map((h, i) => (
                <li key={i} className="rounded-lg border border-orange-200 bg-orange-50/60 px-3 py-2">
                  <p className="flex flex-wrap items-center gap-x-2 font-medium">
                    {h.label}
                    <span className="text-[11px] font-normal text-muted">{CATEGORY_LABEL[h.category]}{h.contract ? ` · ${h.contract}` : ' · whole deal'}{h.layer ? `, layer ${h.layer}` : ''}</span>
                  </p>
                  <p className="text-xs text-slate-700">{h.detail}</p>
                </li>
              ))}
            </ul>
          )}
          <p className="text-[11px] text-muted">
            Fixed rules, version {shown.rule_version}{isPreview ? ', updates as you save' : `, checked ${formatDate(shown.evaluated_at)}`}. No AI takes part in this decision.
          </p>
        </div>
      )}
    </Card>
  )
}

export function PriorityCard({ score, factors, note = "Weighted rules (score × weight), set by the admin. Orders the CUO's triage queue." }: {
  score: number | null | undefined
  factors: PriorityFactor[]
  note?: string
}) {
  return (
    <Card title="Priority" icon={<Gauge size={15} />} actions={<PriorityMeter score={score} />}>
      <ul className="flex flex-col gap-2.5 text-sm">
        {factors.map((f) => (
          <li key={f.factor}>
            <p className="flex items-baseline justify-between gap-2">
              <span className="font-medium">{f.label}</span>
              <span className="font-mono text-xs text-muted tabular">{f.score.toFixed(2)} × {f.weight.toFixed(2)} = {f.contribution.toFixed(2)}</span>
            </p>
            <p className="text-xs text-muted">{f.value}</p>
          </li>
        ))}
      </ul>
      <p className="mt-3 text-[11px] text-muted">{note}</p>
    </Card>
  )
}

export function ActivityList({ activity }: { activity: DealActivity[] }) {
  return (
    <ol className="flex flex-col gap-3 border-l border-line pl-4 text-sm">
      {[...activity].reverse().map((a, i) => (
        <li key={i} className="relative">
          <span className="absolute top-1.5 -left-[21px] h-2 w-2 rounded-full bg-slate-300 ring-2 ring-surface" />
          <p><span className="font-medium">{a.action}</span> <span className="text-muted">· <PersonName email={a.by} /> · {new Date(a.at).toLocaleString()}</span></p>
          {a.note && <p className="text-xs whitespace-pre-line text-slate-700">{a.note}</p>}
        </li>
      ))}
    </ol>
  )
}

type MeetingInfo = Pick<Deal, 'status' | 'next_meeting_at' | 'meeting_kind' | 'meeting_flag'>

/** One line under the status: when the CUO discusses the deal, and the flag when the deadline comes first. */
export function MeetingLine({ deal }: { deal: MeetingInfo }) {
  if (!deal.next_meeting_at && !deal.meeting_flag) return null  // only deals waiting for the CUO (triage, CUO referral)
  return (
    <span className={`flex items-center gap-1 text-[11px] ${deal.meeting_flag ? 'font-semibold text-red-700' : 'text-muted'}`}>
      {deal.meeting_flag ? <AlertTriangle size={11} /> : <CalendarClock size={11} />}
      {deal.next_meeting_at
        ? `${deal.meeting_kind === 'ad_hoc' ? 'Ad-hoc' : '1:1'} ${formatMeeting(deal.next_meeting_at)}`
        : 'No weekly 1:1 set'}
      {deal.meeting_flag && ' · deadline first'}
    </span>
  )
}

/** Book (or cancel) an ad-hoc triage slot; the time is entered in desk time. */
export function AdhocBooker({ deal, compact = false }: {
  deal: Pick<Deal, 'id' | 'meeting_kind' | 'next_meeting_at' | 'quote_deadline' | 'inception'>
  compact?: boolean
}) {
  const { person } = useDealViewer()
  const book = useBookAdhoc()
  const deadline = deal.quote_deadline ?? deal.inception
  // Start from the booked slot, else 09:00 on the deadline day (the latest slot that still clears the flag).
  const [at, setAt] = useState(deal.meeting_kind === 'ad_hoc' && deal.next_meeting_at ? toDeskInput(deal.next_meeting_at) : deadline ? `${deadline}T09:00` : '')
  if (!person) return null
  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex flex-wrap items-center gap-2">
        <label className="sr-only" htmlFor={`adhoc-${deal.id}`}>Ad-hoc slot</label>
        <input id={`adhoc-${deal.id}`} type="datetime-local" value={at} onChange={(e) => setAt(e.target.value)}
          className="rounded-lg border border-line bg-surface px-2 py-1 text-sm focus:border-accent focus:outline-none" />
        <Button variant={compact ? 'secondary' : 'primary'} className="py-1 text-xs" icon={<CalendarClock size={13} />} disabled={!at || book.isPending}
          onClick={() => book.mutate({ dealId: deal.id, by: person.email, at })}>
          {deal.meeting_kind === 'ad_hoc' ? 'Move slot' : 'Book ad-hoc slot'}
        </Button>
        {deal.meeting_kind === 'ad_hoc' && (
          <Button variant="ghost" className="py-1 text-xs" disabled={book.isPending}
            onClick={() => book.mutate({ dealId: deal.id, by: person.email, at: null })}>Cancel slot</Button>
        )}
      </div>
      <ErrorBox error={book.error} />
    </div>
  )
}

export function MeetingCard({ deal }: { deal: DealDetail }) {
  if (!deal.next_meeting_at && !deal.meeting_flag) return null  // triage, or a CUO referral
  const deadline = deal.quote_deadline ?? deal.inception
  return (
    <Card title={deal.status === 'referral' ? 'Referral meeting' : 'Triage meeting'} icon={<CalendarClock size={15} />}>
      <div className="flex flex-col gap-3 text-sm">
        {deal.next_meeting_at ? (
          <p>
            <span className="font-medium">{formatMeeting(deal.next_meeting_at)}</span>
            <span className="block text-xs text-muted">
              {deal.meeting_kind === 'ad_hoc'
                ? <>Ad-hoc slot booked by <PersonName email={deal.adhoc_booked_by} /></>
                : <>Weekly 1:1 between <PersonName email={deal.underwriter} /> and the CUO</>}
            </span>
          </p>
        ) : <p className="text-muted"><PersonName email={deal.underwriter} /> has no weekly 1:1 set.</p>}
        {deal.meeting_flag && (
          <p className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-800">
            <AlertTriangle size={14} className="mt-0.5 shrink-0" />
            The {deal.quote_deadline ? 'quote deadline' : 'inception'} ({formatDate(deadline)}) comes before {deal.next_meeting_at ? 'this meeting' : 'any meeting'}. Book an ad-hoc slot.
          </p>
        )}
        {deal.allowed_actions.includes('schedule') && <AdhocBooker deal={deal} />}
      </div>
    </Card>
  )
}

/** A headline number with how it is computed. */
export function Kpi({ label, value, how }: { label: string; value: string; how: string }) {
  return (
    <div className="rounded-2xl border border-line bg-surface p-4 shadow-card">
      <p className="text-xs tracking-wider text-muted uppercase">{label}</p>
      <p className="mt-1 text-3xl font-semibold tabular">{value}</p>
      <p className="mt-1 text-[11px] leading-snug text-muted">{how}</p>
    </div>
  )
}
