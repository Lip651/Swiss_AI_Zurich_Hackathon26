import { Save } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { useDealReference, useDealRules, useUpdateDealRules } from '../../api/dealHooks'
import type { CountryCode, Currency, DealRules, GateHit, LineOfBusiness } from '../../api/types'
import { Button, Card, ErrorBox, inputClass, Loading, PageHeader } from '../../components/ui'
import { useDealViewer } from '../context'
import { CATEGORY_LABEL, formatDate, LINES, short } from '../labels'

type Criterion = GateHit['criterion']

// Same labels as the backend's gate.CRITERIA, grouped for the switches.
const CRITERIA: { id: Criterion; category: GateHit['category']; label: string }[] = [
  { id: 'limit_size', category: 'size', label: 'Limit at our share above threshold' },
  { id: 'premium_size', category: 'size', label: 'Premium at our share above threshold' },
  { id: 'new_cedent', category: 'client', label: 'New cedent (not on the cedent list)' },
  { id: 'watch_list_cedent', category: 'client', label: 'Cedent on the watch list' },
  { id: 'new_broker', category: 'client', label: 'New broker (not a known broker)' },
  { id: 'triage_line', category: 'line_territory', label: 'Line of business requires triage' },
  { id: 'sanctioned_territory', category: 'line_territory', label: 'Sanctioned territory' },
  { id: 'cat_territory', category: 'line_territory', label: 'Cat-exposed territory on a property / cat contract' },
  { id: 'multi_year', category: 'terms', label: 'Multi-year deal' },
  { id: 'unlimited_reinstatements', category: 'terms', label: 'Unlimited reinstatements' },
  { id: 'retro', category: 'terms', label: 'Retrocession' },
  { id: 'guideline_deviation', category: 'terms', label: 'Deviation from the underwriting guidelines' },
]

function Num({ label, value, onChange, hint, step = 'any' }: { label: string; value: number; onChange: (v: number) => void; hint?: ReactNode; step?: string }) {
  return (
    <label className="flex flex-col gap-1 text-sm">
      <span className="font-medium">{label}</span>
      <input type="number" step={step} min={0} value={value} onChange={(e) => onChange(Number(e.target.value))} className={inputClass} />
      {hint && <span className="text-xs text-muted">{hint}</span>}
    </label>
  )
}

function CountryChecks({ value, onChange }: { value: CountryCode[]; onChange: (v: CountryCode[]) => void }) {
  const { data: reference } = useDealReference()
  return (
    <div className="flex flex-wrap gap-1.5">
      {reference?.countries.map((c) => {
        const on = value.includes(c.code)
        return (
          <button key={c.code} type="button" onClick={() => onChange(on ? value.filter((x) => x !== c.code) : [...value, c.code])}
            className={`rounded-full px-2.5 py-0.5 text-xs ring-1 transition ${on ? 'bg-accent text-white ring-accent' : 'bg-surface text-muted ring-line hover:text-ink'}`}>
            {c.name}
          </button>
        )
      })}
    </div>
  )
}

function RulesForm({ initial, onSave, saving }: { initial: DealRules; onSave: (r: DealRules) => void; saving: boolean }) {
  const [r, setR] = useState<DealRules>(initial)
  const gate = r.gate!
  const priority = r.priority!
  const setGate = (patch: Partial<typeof gate>) => setR({ ...r, gate: { ...gate, ...patch } })
  const setPriority = (patch: Partial<typeof priority>) => setR({ ...r, priority: { ...priority, ...patch } })
  const pricing = r.pricing!
  const setPricing = (patch: Partial<typeof pricing>) => setR({ ...r, pricing: { ...pricing, ...patch } })
  const referral = r.referral!
  const setReferral = (patch: Partial<typeof referral>) => setR({ ...r, referral: { ...referral, ...patch } })
  const budgets = (referral.country_budgets_eur ?? {}) as Record<string, number>
  const referralOff = referral.disabled ?? []
  const disabled = gate.disabled ?? []

  return (
    <form className="flex flex-col gap-5" onSubmit={(e) => { e.preventDefault(); onSave(r) }}>
      <Card title="Gate criteria">
        <p className="mb-3 text-sm text-muted">If any switched-on criterion fires, on the deal or on any one contract, the deal needs a triage with the CUO.</p>
        <div className="grid gap-x-8 gap-y-4 md:grid-cols-2">
          {(Object.keys(CATEGORY_LABEL) as GateHit['category'][]).map((cat) => (
            <div key={cat}>
              <p className="mb-1.5 text-[11px] font-semibold tracking-wider text-muted uppercase">{CATEGORY_LABEL[cat]}</p>
              {CRITERIA.filter((c) => c.category === cat).map((c) => (
                <label key={c.id} className="flex items-center gap-2 py-0.5 text-sm">
                  <input type="checkbox" checked={!disabled.includes(c.id)} className="accent-[var(--color-accent)]"
                    onChange={(e) => setGate({ disabled: e.target.checked ? disabled.filter((x) => x !== c.id) : [...disabled, c.id] })} />
                  {c.label}
                </label>
              ))}
            </div>
          ))}
        </div>
      </Card>

      <Card title="Thresholds and lists">
        <div className="grid gap-4 md:grid-cols-2">
          <Num label="Max limit at our share (EUR)" value={gate.max_limit_eur ?? 0} onChange={(v) => setGate({ max_limit_eur: v })} hint={`EUR ${short(gate.max_limit_eur ?? 0)}`} />
          <Num label="Max premium at our share (EUR)" value={gate.max_premium_eur ?? 0} onChange={(v) => setGate({ max_premium_eur: v })} hint={`EUR ${short(gate.max_premium_eur ?? 0)}`} />
        </div>
        <div className="mt-4 flex flex-col gap-4 text-sm">
          <div>
            <p className="mb-1.5 font-medium">Lines of business that always need triage</p>
            <div className="flex flex-wrap gap-3">
              {LINES.map((l) => (
                <label key={l} className="flex items-center gap-1.5">
                  <input type="checkbox" checked={(gate.triage_lines ?? []).includes(l)} className="accent-[var(--color-accent)]"
                    onChange={(e) => setGate({ triage_lines: e.target.checked ? [...(gate.triage_lines ?? []), l] : (gate.triage_lines ?? []).filter((x) => x !== l) as LineOfBusiness[] })} />
                  {l}
                </label>
              ))}
            </div>
          </div>
          <div><p className="mb-1.5 font-medium">Sanctioned territories</p><CountryChecks value={gate.sanctioned_countries ?? []} onChange={(v) => setGate({ sanctioned_countries: v })} /></div>
          <div><p className="mb-1.5 font-medium">Cat-exposed territories</p><CountryChecks value={gate.cat_exposed_countries ?? []} onChange={(v) => setGate({ cat_exposed_countries: v })} /></div>
          <label className="flex flex-col gap-1">
            <span className="font-medium">Known brokers (one per line)</span>
            <textarea rows={5} value={(gate.known_brokers ?? []).join('\n')} className={inputClass}
              onChange={(e) => setGate({ known_brokers: e.target.value.split('\n').map((b) => b.trim()).filter(Boolean) })} />
          </label>
        </div>
      </Card>

      <Card title="Priority (0-1)">
        <p className="mb-3 text-sm text-muted">priority = deadline × weight + size × weight + client × weight. Weights are normalised to add up to 1.</p>
        <div className="grid gap-4 sm:grid-cols-3">
          <Num label="Deadline weight" value={priority.deadline_weight ?? 0} onChange={(v) => setPriority({ deadline_weight: v })} step="0.05" />
          <Num label="Size weight" value={priority.size_weight ?? 0} onChange={(v) => setPriority({ size_weight: v })} step="0.05" />
          <Num label="Client weight" value={priority.client_weight ?? 0} onChange={(v) => setPriority({ client_weight: v })} step="0.05" />
          <Num label="Deadline horizon (days)" value={priority.deadline_horizon_days ?? 60} onChange={(v) => setPriority({ deadline_horizon_days: v })} step="1"
            hint="A deadline this far away scores 0; today scores 1" />
          <Num label="Full-size premium (EUR)" value={priority.size_premium_eur ?? 0} onChange={(v) => setPriority({ size_premium_eur: v })} hint={`EUR ${short(priority.size_premium_eur ?? 0)} at our share scores 1`} />
          <Num label="Full-size limit (EUR)" value={priority.size_limit_eur ?? 0} onChange={(v) => setPriority({ size_limit_eur: v })} hint={`EUR ${short(priority.size_limit_eur ?? 0)} at our share scores 1`} />
        </div>
        <div className="mt-4 grid gap-4 sm:grid-cols-3">
          {(['key', 'standard', 'other'] as const).map((tier) => (
            <Num key={tier} label={`Client tier "${tier}" score`} value={priority.tier_scores?.[tier] ?? 0} step="0.1"
              onChange={(v) => setPriority({ tier_scores: { ...priority.tier_scores, [tier]: v } as typeof priority.tier_scores })} />
          ))}
        </div>
      </Card>

      <Card title="Referral gate (after pricing)">
        <p className="mb-3 text-sm text-muted">Placeholders until the real CUO referral requirements are known. If any switched-on criterion fires, the CUO decides the referral; otherwise the underwriter decides alone (and may still refer to the CUO).</p>
        <div className="mb-4 flex flex-wrap gap-x-6 gap-y-1 text-sm">
          {([['deal_limit', 'Deal limit above threshold'], ['deal_premium', 'Deal premium above threshold'], ['country_exposure', 'Country exposure above budget'], ['triage_conditions', 'Accepted with conditions at triage']] as const).map(([id, label]) => (
            <label key={id} className="flex items-center gap-2">
              <input type="checkbox" checked={!referralOff.includes(id)} className="accent-[var(--color-accent)]"
                onChange={(e) => setReferral({ disabled: e.target.checked ? referralOff.filter((x) => x !== id) : [...referralOff, id] })} />
              {label}
            </label>
          ))}
        </div>
        <div className="grid gap-4 sm:grid-cols-3">
          <Num label="Deal limit at our share (EUR)" value={referral.max_limit_eur ?? 0} onChange={(v) => setReferral({ max_limit_eur: v })} hint={`EUR ${short(referral.max_limit_eur ?? 0)}`} />
          <Num label="Deal premium at our share (EUR)" value={referral.max_premium_eur ?? 0} onChange={(v) => setReferral({ max_premium_eur: v })} hint={`EUR ${short(referral.max_premium_eur ?? 0)}`} />
          <Num label="Country budget, default (EUR)" value={referral.country_budget_eur ?? 0} onChange={(v) => setReferral({ country_budget_eur: v })}
            hint={`Our live limit per country (pricing, referral, offer): EUR ${short(referral.country_budget_eur ?? 0)}`} />
        </div>
        <p className="mt-4 mb-2 text-sm font-medium">Budgets for particular countries</p>
        <div className="grid gap-4 sm:grid-cols-4">
          {Object.entries(budgets).map(([code, value]) => (
            <Num key={code} label={`${code} budget (EUR)`} value={value} hint={`EUR ${short(value)}`}
              onChange={(v) => setReferral({ country_budgets_eur: { ...budgets, [code]: v } as typeof referral.country_budgets_eur })} />
          ))}
        </div>
      </Card>

      <Card title="Pricing">
        <div className="grid gap-4 sm:grid-cols-3">
          <Num label="Default pricing due date (working days)" value={pricing.due_working_days ?? 5} onChange={(v) => setPricing({ due_working_days: v })} step="1"
            hint="Working days before the quote deadline, when the underwriter doesn't set one" />
        </div>
        <p className="mt-4 mb-2 text-sm font-medium">Pricing priority (orders the pricing lead's queue)</p>
        <p className="mb-3 text-sm text-muted">priority = due date × w + quote deadline × w + size × w + client × w + complexity × w. Weights are normalised to add up to 1.</p>
        <div className="grid gap-4 sm:grid-cols-5">
          <Num label="Pricing due date" value={pricing.due_weight ?? 0} onChange={(v) => setPricing({ due_weight: v })} step="0.05" />
          <Num label="Quote deadline" value={pricing.deadline_weight ?? 0} onChange={(v) => setPricing({ deadline_weight: v })} step="0.05" />
          <Num label="Size" value={pricing.size_weight ?? 0} onChange={(v) => setPricing({ size_weight: v })} step="0.05" />
          <Num label="Client" value={pricing.client_weight ?? 0} onChange={(v) => setPricing({ client_weight: v })} step="0.05" />
          <Num label="Complexity" value={pricing.complexity_weight ?? 0} onChange={(v) => setPricing({ complexity_weight: v })} step="0.05" />
        </div>
        <div className="mt-4 grid gap-4 sm:grid-cols-3">
          <Num label="Due date horizon (days)" value={pricing.due_horizon_days ?? 30} onChange={(v) => setPricing({ due_horizon_days: v })} step="1" hint="A due date this far away scores 0; today scores 1" />
          <Num label="Quote deadline horizon (days)" value={pricing.deadline_horizon_days ?? 60} onChange={(v) => setPricing({ deadline_horizon_days: v })} step="1" />
          <Num label="Full complexity (hours)" value={pricing.complexity_reference_hours ?? 48} onChange={(v) => setPricing({ complexity_reference_hours: v })} step="1"
            hint="Past pricing time (first actuary + review) that scores 1" />
        </div>
        <p className="mt-4 mb-2 text-sm font-medium">Assignment suggestion</p>
        <p className="mb-3 text-sm text-muted">score = line experience × w + country experience × w + continuity × w + availability × w. Suggestions only: the pricing lead decides.</p>
        <div className="grid gap-4 sm:grid-cols-4">
          <Num label="Line experience" value={pricing.assign_line_weight ?? 0} onChange={(v) => setPricing({ assign_line_weight: v })} step="0.05" />
          <Num label="Country experience" value={pricing.assign_country_weight ?? 0} onChange={(v) => setPricing({ assign_country_weight: v })} step="0.05" />
          <Num label="Continuity" value={pricing.assign_continuity_weight ?? 0} onChange={(v) => setPricing({ assign_continuity_weight: v })} step="0.05" />
          <Num label="Availability" value={pricing.assign_availability_weight ?? 0} onChange={(v) => setPricing({ assign_availability_weight: v })} step="0.05" />
        </div>
        <div className="mt-4 grid gap-4 sm:grid-cols-4">
          <Num label="Actuary capacity" value={pricing.actuary_capacity ?? 10} onChange={(v) => setPricing({ actuary_capacity: v })} step="1"
            hint="Open pricings each actuary can carry (open reviews count half). The same for every actuary." />
        </div>
      </Card>

      <Card title="Exchange rates to EUR">
        <div className="grid gap-4 sm:grid-cols-5">
          {(Object.keys(r.fx_to_eur ?? {}) as Currency[]).map((cur) => (
            <Num key={cur} label={`1 ${cur} =`} value={r.fx_to_eur?.[cur] ?? 0} hint="EUR"
              onChange={(v) => setR({ ...r, fx_to_eur: { ...r.fx_to_eur, [cur]: v } as DealRules['fx_to_eur'] })} />
          ))}
        </div>
      </Card>

      <div className="flex justify-end">
        <Button type="submit" disabled={saving} icon={<Save size={15} />}>{saving ? 'Saving…' : 'Save as new version'}</Button>
      </div>
    </form>
  )
}

export default function DealRulesPage() {
  const { person } = useDealViewer()
  const { data, isLoading, error } = useDealRules()
  const save = useUpdateDealRules()
  return (
    <div className="flex max-w-5xl flex-col gap-5">
      <PageHeader title="Gate and priority rules"
        subtitle={data && <>Version {data.version}{data.updated_by ? `, changed by ${data.updated_by} on ${formatDate(data.updated_at)}` : ' (defaults)'}. Past gate results keep the version they were checked with.</>} />
      <ErrorBox error={error ?? save.error} />
      {save.isSuccess && <p className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">Saved. Open deals' priorities were recalculated.</p>}
      {isLoading && <Loading />}
      {data && person && <RulesForm key={data.version} initial={data.rules} saving={save.isPending} onSave={(rules) => save.mutate({ by: person.email, rules })} />}
    </div>
  )
}
