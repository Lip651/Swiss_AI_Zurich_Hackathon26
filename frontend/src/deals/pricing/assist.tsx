// Assignment help: ranked actuaries (with the reasons), how the earlier pricing was found, team workload.
import { Link2, Unlink, Users } from 'lucide-react'
import { useState } from 'react'
import { usePreviousCandidates, usePricingTeam, useSetPrevious } from '../../api/pricingHooks'
import type { ActuaryCandidate, PreviousMatch, PricingDetail } from '../../api/types'
import { Avatar, LoadBar } from '../../components/people'
import { Button, ErrorBox, Loading, Pill } from '../../components/ui'
import { PersonName } from '../components'
import { useDealViewer } from '../context'
import { PRICING_TYPE_LABEL } from '../labels'

/** Pick one actuary from a ranked list; each row says why it ranks where it does. */
export function CandidateList({ name, candidates, value, onChange, limit = 4 }: {
  name: string
  candidates: ActuaryCandidate[]
  value: string
  onChange: (email: string) => void
  limit?: number
}) {
  const [all, setAll] = useState(false)
  const shown = all ? candidates : candidates.slice(0, limit)
  return (
    <div className="flex flex-col gap-1.5">
      {shown.map((c, i) => (
        <label key={c.email} className={`flex cursor-pointer gap-2.5 rounded-lg border px-3 py-2 text-sm transition ${value === c.email ? 'border-accent bg-accent-soft/50' : 'border-line hover:border-accent/40'}`}>
          <input type="radio" name={name} checked={value === c.email} onChange={() => onChange(c.email)} className="mt-1 accent-[var(--color-accent)]" />
          <span className="min-w-0 flex-1">
            <span className="flex flex-wrap items-center gap-2">
              <span className="font-medium">{c.name}</span>
              {i === 0 && <Pill className="bg-ai-soft text-ai">suggested</Pill>}
              {c.at_capacity && <Pill className="bg-red-50 text-red-700 ring-1 ring-red-200">at capacity</Pill>}
              <span className="ml-auto font-mono text-[11px] text-muted tabular" title="Suggestion score, 0-1: line and country experience, continuity and availability, weighted (Rules > Pricing)">
                match {Math.round(c.score * 100)}%
              </span>
            </span>
            <span className="mt-0.5 block text-[11px] leading-snug text-muted">{c.reasons.join(' · ')}</span>
          </span>
        </label>
      ))}
      {candidates.length > limit && (
        <button type="button" onClick={() => setAll(!all)} className="self-start text-xs text-accent hover:underline">
          {all ? 'Show fewer' : `Show all ${candidates.length}`}
        </button>
      )}
    </div>
  )
}

const MATCH_LABEL: Record<PreviousMatch, string> = {
  renewal: 'through the renewal link',
  name: 'by cedent, programme name and layer',
  embedding: 'by meaning (embeddings), after matching cedent, layer, structure and line',
  manual: 'set by the pricing lead',
}

/** How the contract's earlier pricing was found, and (for the lead) the candidates to change it. */
export function PreviousLink({ p }: { p: PricingDetail }) {
  const { person } = useDealViewer()
  const [open, setOpen] = useState(false)
  const canEdit = !!person && (person.is_pricing_lead || person.role === 'admin')
  const { data, isLoading } = usePreviousCandidates(p.id, person?.email, open)
  const save = useSetPrevious()
  const latest = p.history[0]
  return (
    <div className="flex flex-col gap-2 text-xs">
      <p className="text-muted">
        {latest
          ? <>Last time: <b className="text-ink">P-{latest.number} (UWY {latest.underwriting_year})</b>, found {p.previous_match ? MATCH_LABEL[p.previous_match] : 'earlier'}
            {p.previous_match === 'embedding' && p.previous_similarity != null && <> · similarity {Math.round(p.previous_similarity * 100)}%</>}.</>
          : 'No earlier pricing linked: treated as never priced before.'}
        {canEdit && <button type="button" onClick={() => setOpen(!open)} className="ml-2 text-accent hover:underline">{open ? 'Close' : 'Change'}</button>}
      </p>
      {open && canEdit && person && (
        <div className="flex flex-col gap-1.5 rounded-lg border border-line bg-canvas/50 p-2.5">
          {isLoading && <Loading label="Looking for the same contract…" />}
          {data?.length === 0 && <p className="text-muted">No earlier pricing with the same cedent, layer, structure and line.</p>}
          {data?.map((c) => (
            <div key={c.pricing.id} className="flex flex-wrap items-center gap-2">
              <span className="min-w-0 flex-1">
                <b>P-{c.pricing.number}</b> {c.pricing.programme} · UWY {c.pricing.underwriting_year}
                <span className="text-muted"> · {c.pricing.pricing_type ? PRICING_TYPE_LABEL[c.pricing.pricing_type] : ''} · <PersonName email={c.pricing.first_actuary} /></span>
              </span>
              <span className="font-mono text-muted">{c.similarity != null ? `${Math.round(c.similarity * 100)}%` : '–'}{c.same_name ? ' · same name' : ''}</span>
              <Button variant="secondary" className="py-0.5 text-xs" icon={<Link2 size={12} />} disabled={save.isPending || c.pricing.id === p.previous_id}
                onClick={() => save.mutate({ id: p.id, by: person.email, previous_id: c.pricing.id }, { onSuccess: () => setOpen(false) })}>
                {c.pricing.id === p.previous_id ? 'Linked' : 'Link'}
              </Button>
            </div>
          ))}
          {p.previous_id && (
            <Button variant="ghost" className="self-start py-0.5 text-xs" icon={<Unlink size={12} />} disabled={save.isPending}
              onClick={() => save.mutate({ id: p.id, by: person.email, previous_id: null }, { onSuccess: () => setOpen(false) })}>
              Not priced before
            </Button>
          )}
          <p className="text-[11px] text-muted">Same cedent, layer, structure and line, an earlier year; ranked by meaning. The link feeds continuity and complexity.</p>
          <ErrorBox error={save.error} />
        </div>
      )}
    </div>
  )
}

export function TeamLoadCard() {
  const { data } = usePricingTeam()
  return (
    <div className="rounded-xl border border-line bg-surface p-4 shadow-card">
      <p className="mb-2 flex items-center gap-1.5 text-sm font-semibold"><Users size={15} className="text-muted" />Team workload</p>
      <ul className="grid gap-x-6 gap-y-2 sm:grid-cols-2 xl:grid-cols-3">
        {data?.map((a) => (
          <li key={a.email} className="flex items-center gap-2.5 text-sm">
            <Avatar name={a.name} email={a.email} size="sm" />
            <span className="min-w-0 flex-1">
              <span className="block truncate font-medium">{a.name}{a.is_pricing_lead && <span className="ml-1 text-[11px] font-normal text-amber-600">lead</span>}</span>
              <span className="block text-[11px] text-muted">{a.open_first} open pricing{a.open_first === 1 ? '' : 's'} + {a.open_review} open review{a.open_review === 1 ? '' : 's'}</span>
              <span className="block text-[11px] text-muted">{a.completed_30d} pricing{a.completed_30d === 1 ? '' : 's'} completed as first actuary in the last 30 days</span>
            </span>
            <LoadBar open={a.open_first + 0.5 * a.open_review} capacity={a.capacity} />
          </li>
        ))}
      </ul>
      <p className="mt-2 text-[11px] text-muted">Load = open pricings + half the open reviews, out of the actuary capacity (Rules → Actuary capacity). Open = assigned or in progress, right now.</p>
    </div>
  )
}
