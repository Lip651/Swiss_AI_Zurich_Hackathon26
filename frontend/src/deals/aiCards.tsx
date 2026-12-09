// AI cards on the deal screen: last year's triage, similar past deals, the triage briefing.
// Citations ([D-123] deals, [G-...] guidelines) link to what the AI was given; nothing else is shown as a source.
import { BookOpen, History, Layers, RefreshCw, Sparkles } from 'lucide-react'
import { Fragment, useState } from 'react'
import { Link } from 'react-router-dom'
import { useDraftBriefing, useSimilarDeals } from '../api/dealHooks'
import type { DealDetail, KnowledgeSource } from '../api/types'
import { Button, Card, ErrorBox, Field, Loading, Pill } from '../components/ui'
import { PersonName } from './components'
import { useDealViewer } from './context'
import { DECISION_LABEL, formatDate, isSentBack, STATUS_STYLE } from './labels'
import { cedentsLabel } from './contracts'

/** Text with [D-123] / [G-...] citations turned into links / chips. Unknown refs are shown struck through. */
export function Cited({ text, sources }: { text: string; sources: KnowledgeSource[] }) {
  const [open, setOpen] = useState<string | null>(null)
  const parts = text.split(/(\[(?:D-\d+|G-[a-z0-9-]+)\])/g)
  const shown = sources.find((s) => s.ref_id === open)
  return (
    <>
      {parts.map((part, i) => {
        const ref = part.match(/^\[(.+)\]$/)?.[1]
        if (!ref) return <Fragment key={i}>{part}</Fragment>
        const source = sources.find((s) => s.ref_id === ref)
        if (!source) return <span key={i} title="Not among the sources the AI was given" className="mx-0.5 rounded bg-red-50 px-1 font-mono text-[10px] text-red-700 line-through">{ref}</span>
        if (source.kind === 'deal' && source.deal_id) {
          return <Link key={i} to={`/deals/${source.deal_id}`} title={source.title}
            className="mx-0.5 inline-flex rounded bg-ai-soft px-1 align-baseline font-mono text-[10px] leading-4 text-ai hover:brightness-95">{ref}</Link>
        }
        return (
          <button key={i} type="button" title={source.title} onClick={() => setOpen(open === ref ? null : ref)}
            className="mx-0.5 inline-flex rounded bg-accent-soft px-1 align-baseline font-mono text-[10px] leading-4 text-accent hover:brightness-95">{ref}</button>
        )
      })}
      {shown && (
        <span className="mt-1 block rounded-lg border border-line bg-surface p-2 text-xs text-slate-700">
          <span className="font-medium">{shown.title}.</span> {shown.snippet}
        </span>
      )}
    </>
  )
}

export function PreviousCard({ deal }: { deal: DealDetail }) {
  const p = deal.previous
  if (!p) return null
  return (
    <Card title={`Last time: UWY ${p.underwriting_year ?? '?'}`} icon={<History size={15} />}
      actions={<Link to={`/deals/${p.id}`} className="text-xs text-accent hover:underline">#{p.number}</Link>}>
      <dl className="text-sm">
        <Field label="Outcome"><Pill className={STATUS_STYLE[p.status][0]}>{STATUS_STYLE[p.status][1]}</Pill></Field>
        <Field label="Gate">{p.triage_required == null ? 'not submitted' : p.triage_required ? p.triage_reasons.join(' · ') || 'triage required' : 'triage not required'}</Field>
        {p.cuo_decision && <Field label="CUO">{DECISION_LABEL[p.cuo_decision]}{p.decided_by && <>, <PersonName email={p.decided_by} /> {formatDate(p.decided_at)}</>}</Field>}
        {p.cuo_conditions && <Field label="Conditions"><span className="whitespace-pre-line">{p.cuo_conditions}</span></Field>}
        {p.cuo_notes && <Field label="Notes"><span className="whitespace-pre-line">{p.cuo_notes}</span></Field>}
        {p.decline_reason && <Field label="Declined">{p.decline_reason}</Field>}
      </dl>
    </Card>
  )
}

export function SimilarDealsCard({ deal }: { deal: DealDetail }) {
  const { person } = useDealViewer()
  const { data, isLoading, error } = useSimilarDeals(deal.id, person?.email)
  const rows = data?.filter((s) => s.deal.id !== deal.previous?.id) ?? []
  return (
    <Card title="Similar past deals" icon={<Layers size={15} />}>
      <ErrorBox error={error} />
      {isLoading && <Loading label="Searching…" />}
      {data && rows.length === 0 && <p className="text-sm text-muted">No closed deal you can see is close enough to this one.</p>}
      <ul className="flex flex-col gap-3 text-sm">
        {rows.map((s) => (
          <li key={s.deal.id}>
            <p className="flex flex-wrap items-baseline justify-between gap-x-2">
              <Link to={`/deals/${s.deal.id}`} className="font-medium hover:text-accent">#{s.deal.number} {cedentsLabel(s.deal)} · {s.deal.name}</Link>
              {s.similarity != null && <span className="font-mono text-[11px] text-muted" title="Embedding similarity of the whole deal">{Math.round(s.similarity * 100)}%</span>}
            </p>
            <p className="text-xs text-muted">
              UWY {s.deal.underwriting_year} · {s.deal.lines.join(" + ") || "no line"} · {STATUS_STYLE[s.deal.status][1].toLowerCase()}
              {s.deal.cuo_decision && ` · CUO ${DECISION_LABEL[s.deal.cuo_decision].toLowerCase()}`}
              {s.renewal_chain && ' · same programme'}
            </p>
            {s.cuo_conditions && <p className="text-xs">Conditions: {s.cuo_conditions}</p>}
            {s.triage_reasons.length > 0 && <p className="text-[11px] text-muted">Gate: {s.triage_reasons.join(' · ')}</p>}
          </li>
        ))}
      </ul>
      <p className="mt-3 text-[11px] text-muted">Found by meaning (embeddings) among closed deals you may see. Shown for context: they don't decide anything.</p>
    </Card>
  )
}

export function BriefingCard({ deal }: { deal: DealDetail }) {
  const { person, role } = useDealViewer()
  const draft = useDraftBriefing()
  if (deal.status !== 'triage_required' && (!deal.briefing || isSentBack(deal))) return null  // sent back: no triage case any more
  const canDraft = deal.status === 'triage_required' && (role === 'cuo' || role === 'admin' || person?.email === deal.underwriter)
  const b = deal.briefing
  const sources = b?.sources ?? []
  return (
    <Card title="Triage briefing" icon={<Sparkles size={15} className="text-ai" />}
      actions={canDraft && person && (
        <Button variant={b ? 'ghost' : 'ai'} className="py-1 text-xs" icon={b ? <RefreshCw size={13} /> : <Sparkles size={13} />} disabled={draft.isPending}
          onClick={() => draft.mutate({ dealId: deal.id, by: person.email })}>
          {draft.isPending ? 'Drafting…' : b ? 'Redraft' : 'Draft briefing'}
        </Button>
      )}>
      <ErrorBox error={draft.error} />
      {!b && !draft.isPending && (
        <p className="text-sm text-muted">
          A one-page note for the triage discussion: the deal, why it's in triage, last year and similar deals, the guidelines that apply, and questions to ask.
          {!canDraft && ' The CUO or the underwriter can draft it.'}
        </p>
      )}
      {draft.isPending && <Loading label="Reading the deal, the precedents and the guidelines…" />}
      {b && !draft.isPending && (
        <div className="flex flex-col gap-3 text-sm">
          <p className="leading-relaxed"><Cited text={b.briefing.summary} sources={sources} /></p>
          {([['Key risks', b.briefing.key_risks], ['Precedents', b.briefing.precedents], ['Questions for the underwriter', b.briefing.questions]] as const).map(([title, items]) => (
            items.length > 0 && (
              <div key={title}>
                <p className="mb-1 text-[11px] font-semibold tracking-wider text-muted uppercase">{title}</p>
                <ul className="flex list-disc flex-col gap-1 pl-5">
                  {items.map((item, i) => <li key={i}><Cited text={item} sources={sources} /></li>)}
                </ul>
              </div>
            )
          ))}
          <p className="flex flex-wrap items-center gap-1 border-t border-line pt-2 text-[11px] text-muted">
            <BookOpen size={11} />
            <span>
              {b.model === 'heuristic' ? 'Built from the facts by rules (no AI model available)' : `Drafted by ${b.model}`}, {formatDate(b.generated_at)} for <PersonName email={b.generated_by} />.
              {' '}Sources: {sources.map((s) => s.ref_id).join(', ') || 'none'}. It informs the discussion; the CUO decides.
            </span>
          </p>
        </div>
      )}
    </Card>
  )
}
