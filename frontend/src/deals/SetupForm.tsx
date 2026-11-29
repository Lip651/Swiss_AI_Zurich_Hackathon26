// The submission setup: deal fields plus the contract editor. Used by "New deal" and the deal screen.
// The AI can pre-fill it from the broker email (every AI value is marked until a person touches it), and
// earlier versions of the same programme (cedent + deal name) are offered as the starting point.
import { Copy, History, Plus, Save, Sparkles, Trash2, X } from 'lucide-react'
import { useEffect, useState, type FormEvent, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { fetchRenewalTemplate, useCedents, useDealReference, useDealRules, useExtractSubmission, useRenewalCandidates } from '../api/dealHooks'
import type { ContractIn, CountryCode, DealExtraction, DealFields, ExtractedContract, LineOfBusiness } from '../api/types'
import { Button, Card, ErrorBox, inputClass, Pill } from '../components/ui'
import { useSelectedModel } from '../model/context'
import { useDealViewer } from './context'
import { CURRENCIES, DECISION_LABEL, LINES, short, STATUS_STYLE, STRUCTURES } from './labels'

const newContract = (layer: number, currency: ContractIn['currency'] = 'EUR'): ContractIn => ({
  layer, structure: 'xl_cat', limit_amount: 0, retention_amount: 0, premium_amount: 0, currency, share_pct: 10,
  commission_pct: null, profit_commission_pct: null, unlimited_reinstatements: false, deviations: null, lines: [],
})

/** A contract as the AI read it; unknown amounts start at 0 for the person to fill in. */
const fromExtracted = (c: ExtractedContract, i: number): ContractIn => ({
  ...newContract(c.layer ?? i + 1, c.currency ?? 'EUR'),
  structure: c.structure ?? 'xl_cat',
  limit_amount: c.limit_amount ?? 0, retention_amount: c.retention_amount ?? 0, premium_amount: c.premium_amount ?? 0,
  share_pct: c.share_pct ?? 10, commission_pct: c.commission_pct, profit_commission_pct: c.profit_commission_pct,
  unlimited_reinstatements: c.unlimited_reinstatements ?? false, deviations: c.deviations,
})

const AiTag = () => <Pill className="bg-ai-soft px-1.5 py-0 text-[10px] text-ai">AI · check</Pill>

function Labeled({ label, hint, children, className = '', ai = false }: {
  label: string; hint?: ReactNode; children: ReactNode; className?: string; ai?: boolean
}) {
  return (
    <label className={`flex flex-col gap-1 text-sm ${className}`}>
      <span className="flex items-center gap-1.5 font-medium">{label}{ai && <AiTag />}</span>
      {children}
      {hint && <span className="text-xs text-muted">{hint}</span>}
    </label>
  )
}

const numberOrNull = (v: string) => (v === '' ? null : Number(v))

function CountryPicker({ value, onChange }: { value: CountryCode[]; onChange: (v: CountryCode[]) => void }) {
  const { data: reference } = useDealReference()
  const names = new Map(reference?.countries.map((c) => [c.code, c.name]))
  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex min-h-9 flex-wrap items-center gap-1.5 rounded-lg border border-line bg-surface px-2 py-1.5">
        {value.map((c) => (
          <span key={c} className="inline-flex items-center gap-1 rounded bg-accent-soft px-1.5 py-0.5 text-xs text-accent">
            {names.get(c) ?? c}
            <button type="button" aria-label={`Remove ${names.get(c) ?? c}`} onClick={() => onChange(value.filter((x) => x !== c))}><X size={12} /></button>
          </span>
        ))}
        <select aria-label="Add country" value="" onChange={(e) => e.target.value && onChange([...value, e.target.value as CountryCode])}
          className="min-w-32 flex-1 bg-transparent text-sm text-muted focus:outline-none">
          <option value="">{value.length ? 'Add…' : 'Pick the countries covered…'}</option>
          {reference?.countries.filter((c) => !value.includes(c.code)).map((c) => <option key={c.code} value={c.code}>{c.name}</option>)}
        </select>
      </div>
    </div>
  )
}

/** Lines of a contract: none ticked = the deal's line; a multi-line contract ticks several. */
function ContractLines({ value, dealLine, onChange }: { value: LineOfBusiness[]; dealLine: LineOfBusiness | null | undefined; onChange: (v: LineOfBusiness[]) => void }) {
  const [open, setOpen] = useState(value.length > 1)
  if (!open) {
    return (
      <button type="button" onClick={() => setOpen(true)} className="self-start text-[11px] text-accent hover:underline">
        {value.length ? `Lines: ${value.join(' + ')}` : `Line: ${dealLine ?? 'the deal\'s line'}`} · multi-line contract?
      </button>
    )
  }
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-muted">
      <span>Lines covered (a multi-line contract ticks several; none = the deal's line):</span>
      {LINES.map((l) => (
        <label key={l} className="flex items-center gap-1">
          <input type="checkbox" checked={value.includes(l)} className="accent-[var(--color-accent)]"
            onChange={(e) => onChange(e.target.checked ? [...value, l] : value.filter((x) => x !== l))} />
          {l}
        </label>
      ))}
    </div>
  )
}

type Terms = Pick<ContractIn, 'commission_pct' | 'profit_commission_pct' | 'unlimited_reinstatements' | 'deviations'>
const cell = 'rounded-md border border-line bg-surface px-2 py-1 text-sm focus:border-accent focus:outline-none'

/** One layer of a contract: its amounts, currency, share and lines. The terms belong to the contract. */
function LayerRow({ c, dealLine, onChange, onRemove }: { c: ContractIn; dealLine?: LineOfBusiness | null; onChange: (c: ContractIn) => void; onRemove: () => void }) {
  const set = <K extends keyof ContractIn>(key: K, value: ContractIn[K]) => onChange({ ...c, [key]: value })
  const amount = (key: 'limit_amount' | 'retention_amount' | 'premium_amount', label: string) => (
    <label className="flex flex-col gap-0.5 text-[11px] text-muted">
      {label}
      <input type="number" min={0} step="any" value={c[key] ?? 0} onChange={(e) => set(key, Number(e.target.value))} className={`${cell} w-32 tabular`} />
      <span className="tabular">{c.currency} {short(c[key] ?? 0)}</span>
    </label>
  )
  return (
    <div className="flex flex-col gap-2 rounded-lg border border-line bg-surface p-3">
      <div className="flex flex-wrap items-start gap-3">
        <label className="flex flex-col gap-0.5 text-[11px] text-muted">
          Layer
          <input type="number" min={1} value={c.layer ?? 1} onChange={(e) => set('layer', Number(e.target.value))} className={`${cell} w-16`} />
        </label>
        <label className="flex flex-col gap-0.5 text-[11px] text-muted">
          Currency
          <select value={c.currency} onChange={(e) => set('currency', e.target.value as ContractIn['currency'])} className={cell}>
            {CURRENCIES.map((x) => <option key={x}>{x}</option>)}
          </select>
        </label>
        {amount('limit_amount', 'Limit (100%)')}
        {amount('retention_amount', 'Retention / attachment')}
        {amount('premium_amount', 'Premium EPI (100%)')}
        <label className="flex flex-col gap-0.5 text-[11px] text-muted">
          Our share %
          <input type="number" min={0.01} max={100} step="any" value={c.share_pct} onChange={(e) => set('share_pct', Number(e.target.value))} className={`${cell} w-20`} />
        </label>
        <button type="button" onClick={onRemove} aria-label={`Remove layer ${c.layer}`} className="ml-auto rounded-md p-1.5 text-muted hover:bg-red-50 hover:text-red-600"><Trash2 size={15} /></button>
      </div>
      <ContractLines value={c.lines ?? []} dealLine={dealLine} onChange={(v) => set('lines', v)} />
    </div>
  )
}

/** A contract = all layers of one structure. They go through the whole flow together (one pricing) and
 *  share the contract's terms, entered once here. */
function ContractGroup({ structure, layers, taken, dealLine, onStructure, onTerms, onLayer, onAddLayer, onRemoveLayer, onRemove }: {
  structure: ContractIn['structure']; layers: ContractIn[]; taken: ContractIn['structure'][]; dealLine?: LineOfBusiness | null
  onStructure: (s: ContractIn['structure']) => void; onTerms: (t: Partial<Terms>) => void; onLayer: (i: number, c: ContractIn) => void
  onAddLayer: () => void; onRemoveLayer: (i: number) => void; onRemove: () => void
}) {
  const { data: reference } = useDealReference()
  const t = layers[0]  // the terms, the same on every layer
  return (
    <div className="flex flex-col gap-3 rounded-lg border border-line bg-canvas/50 p-3">
      <div className="flex flex-wrap items-end gap-3">
        <label className="flex flex-col gap-0.5 text-[11px] text-muted">
          Structure
          <select value={structure} onChange={(e) => onStructure(e.target.value as ContractIn['structure'])} className={`${cell} font-medium text-ink`}>
            {STRUCTURES.map((s) => <option key={s} value={s} disabled={s !== structure && taken.includes(s)}>{reference?.structure_labels[s] ?? s}</option>)}
          </select>
        </label>
        <span className="pb-1.5 text-xs text-muted">{layers.length} layer{layers.length > 1 ? 's' : ''}, priced together</span>
        <Button type="button" variant="ghost" icon={<Plus size={14} />} className="ml-auto py-1 text-xs" onClick={onAddLayer}>Add layer</Button>
        <button type="button" onClick={onRemove} aria-label={`Remove the ${structure} contract`} className="rounded-md p-1.5 text-muted hover:bg-red-50 hover:text-red-600"><Trash2 size={15} /></button>
      </div>
      <div className="flex flex-wrap items-end gap-3 border-b border-line pb-3">
        <span className="w-full text-[11px] font-semibold tracking-wider text-muted uppercase">Terms (every layer)</span>
        <label className="flex flex-col gap-0.5 text-[11px] text-muted">
          Commission %
          <input type="number" min={0} max={100} step="any" value={t.commission_pct ?? ''} onChange={(e) => onTerms({ commission_pct: numberOrNull(e.target.value) })} className={`${cell} w-20`} />
        </label>
        <label className="flex flex-col gap-0.5 text-[11px] text-muted">
          Profit comm. %
          <input type="number" min={0} max={100} step="any" value={t.profit_commission_pct ?? ''} onChange={(e) => onTerms({ profit_commission_pct: numberOrNull(e.target.value) })} className={`${cell} w-20`} />
        </label>
        <label className="flex items-center gap-1.5 pb-1.5 text-xs">
          <input type="checkbox" checked={t.unlimited_reinstatements ?? false} onChange={(e) => onTerms({ unlimited_reinstatements: e.target.checked })} className="accent-[var(--color-accent)]" />
          Unlimited reinstatements
        </label>
        <label className="flex min-w-60 flex-1 flex-col gap-0.5 text-[11px] text-muted">
          Deviations from guidelines
          <input value={t.deviations ?? ''} onChange={(e) => onTerms({ deviations: e.target.value || null })} placeholder="None" className={cell} />
        </label>
      </div>
      {layers.map((c, i) => (
        <LayerRow key={i} c={c} dealLine={dealLine} onChange={(next) => onLayer(i, next)} onRemove={() => onRemoveLayer(i)} />
      ))}
    </div>
  )
}

/** The contracts: layers grouped by structure (first appearance order), with their index in the flat list. */
function groupContracts(contracts: ContractIn[]): { structure: ContractIn['structure']; items: { c: ContractIn; i: number }[] }[] {
  const groups: { structure: ContractIn['structure']; items: { c: ContractIn; i: number }[] }[] = []
  contracts.forEach((c, i) => {
    const g = groups.find((x) => x.structure === c.structure)
    if (g) g.items.push({ c, i })
    else groups.push({ structure: c.structure, items: [{ c, i }] })
  })
  for (const g of groups) g.items.sort((a, b) => (a.c.layer ?? 1) - (b.c.layer ?? 1))
  return groups
}

function useDebounced<T>(value: T, ms = 400): T {
  const [debounced, setDebounced] = useState(value)
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), ms)
    return () => clearTimeout(timer)
  }, [value, ms])
  return debounced
}

/** "Seen before": earlier deals of the same programme, found by cedent + deal name. */
function RenewalBanner({ f, dealId, onCopy }: { f: DealFields; dealId?: string; onCopy: (fields: DealFields, number: number) => void }) {
  const { person } = useDealViewer()
  const cedent = useDebounced(f.cedent.trim())
  const name = useDebounced(f.name.trim())
  const { data: candidates } = useRenewalCandidates(f.renewal_of ? undefined : person?.email, cedent, name, dealId)
  const [copying, setCopying] = useState<string | null>(null)
  const [error, setError] = useState<unknown>(null)
  if (f.renewal_of || !candidates?.length || !person) return null
  const copy = async (id: string, number: number) => {
    setCopying(id)
    setError(null)
    try {
      onCopy(await fetchRenewalTemplate(id, person.email), number)
    } catch (err) {
      setError(err)
    } finally {
      setCopying(null)
    }
  }
  return (
    <div className="mb-4 rounded-lg border border-ai/30 bg-ai-soft/40 p-3 text-sm">
      <p className="mb-2 flex items-center gap-1.5 font-medium text-ai"><History size={15} />We have seen this programme before</p>
      <ul className="flex flex-col gap-2">
        {candidates.map(({ deal: d, score, semantic_similarity: sem }) => {
          const duplicate = !!f.underwriting_year && d.underwriting_year === f.underwriting_year
          return (
            <li key={d.id} className="flex flex-wrap items-center gap-x-3 gap-y-1">
              <Link to={`/deals/${d.id}`} target="_blank" className="font-medium hover:text-accent">#{d.number} {d.cedent} · {d.name} · UWY {d.underwriting_year}</Link>
              <Pill className={STATUS_STYLE[d.status][0]}>{STATUS_STYLE[d.status][1]}</Pill>
              {d.cuo_decision && <span className="text-xs text-muted">CUO: {DECISION_LABEL[d.cuo_decision].toLowerCase()}</span>}
              {duplicate && <Pill className="bg-red-50 text-red-700 ring-1 ring-red-200">same year: possible duplicate</Pill>}
              <span className="text-[11px] text-muted" title="Cedent + deal name decide; the embedding similarity only supports">
                match {Math.round(score * 100)}%{sem != null ? ` · meaning ${Math.round(sem * 100)}%` : ''}
              </span>
              {!duplicate && (
                <Button type="button" variant="secondary" className="ml-auto py-1 text-xs" icon={<Copy size={13} />} disabled={copying !== null}
                  onClick={() => copy(d.id, d.number)}>{copying === d.id ? 'Copying…' : 'Copy from it'}</Button>
              )}
            </li>
          )
        })}
      </ul>
      <p className="mt-2 text-[11px] text-muted">Copying takes every field except the dates, which roll forward a year. The earlier triage outcome is shown on the deal.</p>
      <ErrorBox error={error} />
    </div>
  )
}

export default function SetupForm({ initial, onSave, saving, saveLabel = 'Save setup', extra, dealId }: {
  initial: DealFields
  onSave: (fields: DealFields) => void
  saving: boolean
  saveLabel?: string
  /** Rendered above the save button (e.g. the underwriter picker on "New deal"). */
  extra?: ReactNode
  /** The deal being edited (never offered as its own earlier version). */
  dealId?: string
}) {
  const [f, setF] = useState<DealFields>(initial)
  const [ai, setAi] = useState<Set<string>>(new Set())  // fields the AI filled that nobody has touched yet
  const [extraction, setExtraction] = useState<DealExtraction | null>(null)
  const [copiedFrom, setCopiedFrom] = useState<number | null>(null)
  const { person } = useDealViewer()
  const { model } = useSelectedModel()
  const extract = useExtractSubmission()
  const { data: cedents } = useCedents()
  const { data: rules } = useDealRules()
  const set = <K extends keyof DealFields>(key: K, value: DealFields[K]) => {
    setF((prev) => ({ ...prev, [key]: value }))
    setAi((prev) => { const next = new Set(prev); next.delete(key); return next })
  }
  const contracts = f.contracts ?? []
  const groups = groupContracts(contracts)
  const cedent = cedents?.find((c) => c.name === f.cedent.trim())
  const knownBroker = !f.broker || rules?.rules.gate?.known_brokers?.includes(f.broker)

  const prefill = () => person && extract.mutate({ by: person.email, text: f.submission_text ?? '', model }, {
    onSuccess: (result) => {
      const { contracts: read, ...fields } = result.extracted
      const patch: Partial<DealFields> = {}
      for (const key of result.filled) {
        if (key !== 'contracts') (patch as Record<string, unknown>)[key] = (fields as Record<string, unknown>)[key]
      }
      if (read.length) patch.contracts = read.map(fromExtracted)
      setF((prev) => ({ ...prev, ...patch }))
      setAi(new Set(result.filled))
      setExtraction(result)
    },
  })

  const copyFrom = (template: DealFields, number: number) => {
    setF((prev) => ({ ...template, submission_text: prev.submission_text || template.submission_text }))
    setAi(new Set())
    setCopiedFrom(number)
  }

  const submit = (e: FormEvent) => {
    e.preventDefault()
    onSave(f)
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-4">
      <Card title="Submission" icon={<Sparkles size={15} />}>
        <Labeled label="Broker email / slip text" hint="Paste it here: the AI can pre-fill the setup from it. Cedent data files (triangles, losses, exposures) are attached on the deal screen.">
          <textarea rows={5} value={f.submission_text ?? ''} onChange={(e) => set('submission_text', e.target.value)} className={inputClass} />
        </Labeled>
        <div className="mt-3 flex flex-wrap items-center gap-3">
          <Button type="button" variant="ai" icon={<Sparkles size={14} />} disabled={(f.submission_text ?? '').trim().length < 20 || extract.isPending} onClick={prefill}>
            {extract.isPending ? 'Reading…' : 'Pre-fill with AI'}
          </Button>
          {extraction && (
            <span className="text-xs text-muted">
              Filled {extraction.filled.length} field{extraction.filled.length === 1 ? '' : 's'} with {extraction.model}. Check everything marked <AiTag /> before saving.
            </span>
          )}
        </div>
        {extraction?.notes.map((n) => <p key={n} className="mt-1 text-xs text-ai">{n}</p>)}
        <div className="mt-2"><ErrorBox error={extract.error} /></div>
      </Card>

      <Card title="Deal">
        <RenewalBanner f={f} dealId={dealId} onCopy={copyFrom} />
        {f.renewal_of && (
          <p className="mb-4 flex items-center gap-1.5 rounded-lg bg-canvas px-3 py-2 text-xs text-muted">
            <History size={13} />Renewal of <Link to={`/deals/${f.renewal_of}`} target="_blank" className="text-accent hover:underline">{copiedFrom ? `#${copiedFrom}` : 'an earlier deal'}</Link>{copiedFrom && ': fields copied, dates rolled forward a year. Check and save.'}
          </p>
        )}
        <div className="grid gap-4 md:grid-cols-2">
          <Labeled label="Deal / programme name" ai={ai.has('name')}>
            <input required value={f.name} onChange={(e) => set('name', e.target.value)} placeholder="e.g. Property Cat XL" className={inputClass} />
          </Labeled>
          <Labeled label="Cedent" ai={ai.has('cedent')} hint={f.cedent.trim() && (cedent
            ? `${cedent.tier === 'key' ? 'Key client' : cedent.tier === 'standard' ? 'Standard client' : 'Other client'}${cedent.watch_list ? ' · on the watch list' : ''}`
            : 'Not on the cedent list: counts as a new cedent at the gate')}>
            <input required list="cedent-list" value={f.cedent} onChange={(e) => set('cedent', e.target.value)} placeholder="Start typing…" className={inputClass} />
            <datalist id="cedent-list">{cedents?.map((c) => <option key={c.name} value={c.name} />)}</datalist>
          </Labeled>
          <Labeled label="Broker" ai={ai.has('broker')} hint={!knownBroker ? 'Not one of our known brokers: counts as a new broker' : 'Leave empty for direct business'}>
            <input list="broker-list" value={f.broker ?? ''} onChange={(e) => set('broker', e.target.value || null)} className={inputClass} />
            <datalist id="broker-list">{rules?.rules.gate?.known_brokers?.map((b) => <option key={b} value={b} />)}</datalist>
          </Labeled>
          <Labeled label="Countries covered" ai={ai.has('countries')} hint="Decides which country offices see the deal">
            <CountryPicker value={f.countries ?? []} onChange={(v) => set('countries', v)} />
          </Labeled>
          <Labeled label="Line of business" ai={ai.has('line_of_business')}>
            <select value={f.line_of_business ?? ''} onChange={(e) => set('line_of_business', (e.target.value || null) as LineOfBusiness | null)} className={inputClass}>
              <option value="">Choose…</option>
              {LINES.map((l) => <option key={l}>{l}</option>)}
            </select>
          </Labeled>
          <div className="grid grid-cols-2 gap-3">
            <Labeled label="Business type" ai={ai.has('business_type')}>
              <select value={f.business_type} onChange={(e) => set('business_type', e.target.value as DealFields['business_type'])} className={inputClass}>
                <option value="treaty">Treaty</option>
                <option value="facultative">Facultative</option>
              </select>
            </Labeled>
            <Labeled label="New or renewal" ai={ai.has('new_business')}>
              <select value={f.new_business ? 'new' : 'renewal'} onChange={(e) => set('new_business', e.target.value === 'new')} className={inputClass}>
                <option value="new">New business</option>
                <option value="renewal">Renewal</option>
              </select>
            </Labeled>
          </div>
        </div>
      </Card>

      <Card title="Period">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Labeled label="Underwriting year" ai={ai.has('underwriting_year')}>
            <input type="number" min={2000} max={2100} value={f.underwriting_year ?? ''} onChange={(e) => set('underwriting_year', numberOrNull(e.target.value))} className={inputClass} />
          </Labeled>
          <Labeled label="Inception" ai={ai.has('inception')}>
            <input type="date" value={f.inception ?? ''} onChange={(e) => set('inception', e.target.value || null)} className={inputClass} />
          </Labeled>
          <Labeled label="Expiry" ai={ai.has('expiry')}>
            <input type="date" value={f.expiry ?? ''} onChange={(e) => set('expiry', e.target.value || null)} className={inputClass} />
          </Labeled>
          <Labeled label="Quote deadline" ai={ai.has('quote_deadline')} hint="Drives the priority">
            <input type="date" value={f.quote_deadline ?? ''} onChange={(e) => set('quote_deadline', e.target.value || null)} className={inputClass} />
          </Labeled>
        </div>
        <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Labeled label="Pricing due date" hint={`When you need the pricing. Empty: ${rules?.rules.pricing?.due_working_days ?? 5} working days before the quote deadline`}>
            <input type="date" value={f.pricing_due_date ?? ''} onChange={(e) => set('pricing_due_date', e.target.value || null)} className={inputClass} />
          </Labeled>
        </div>
        <div className="mt-3 flex flex-wrap gap-5 text-sm">
          <label className="flex items-center gap-1.5"><input type="checkbox" checked={f.multi_year ?? false} onChange={(e) => set('multi_year', e.target.checked)} className="accent-[var(--color-accent)]" />Multi-year{ai.has('multi_year') && <AiTag />}</label>
          <label className="flex items-center gap-1.5"><input type="checkbox" checked={f.retro ?? false} onChange={(e) => set('retro', e.target.checked)} className="accent-[var(--color-accent)]" />Retrocession{ai.has('retro') && <AiTag />}</label>
        </div>
      </Card>

      <Card title={<>Contracts ({groups.length}){contracts.length > groups.length && <span className="font-normal text-muted"> · {contracts.length} layers</span>}{ai.has('contracts') && <AiTag />}</>}
        actions={<Button type="button" variant="secondary" icon={<Plus size={14} />} className="py-1 text-xs"
          onClick={() => set('contracts', [...contracts, { ...newContract(1, contracts.at(-1)?.currency), structure: STRUCTURES.find((s) => !groups.some((g) => g.structure === s)) ?? 'xl_cat' }])}>Add contract</Button>}>
        {contracts.length === 0 ? <p className="text-sm text-muted">No contracts yet. A deal needs at least one before it can go through the gate.</p> : (
          <div className="flex flex-col gap-3">
            <p className="text-xs text-muted">All layers of the same structure are one contract: they are priced, referred and offered together, and share the contract's terms.</p>
            {groups.map((g) => {
              const mine = new Set(g.items.map((x) => x.i))
              const update = (fn: (c: ContractIn) => ContractIn) => set('contracts', contracts.map((x, j) => (mine.has(j) ? fn(x) : x)))
              return (
                <ContractGroup key={g.structure} structure={g.structure} layers={g.items.map((x) => x.c)} taken={groups.map((x) => x.structure)} dealLine={f.line_of_business}
                  onStructure={(structure) => update((c) => ({ ...c, structure }))}
                  onTerms={(terms) => update((c) => ({ ...c, ...terms }))}
                  onLayer={(k, next) => set('contracts', contracts.map((x, j) => (j === g.items[k].i ? next : x)))}
                  onAddLayer={() => {
                    const top = g.items.at(-1)!.c
                    set('contracts', [...contracts, { ...newContract((top.layer ?? 1) + 1, top.currency), structure: g.structure, share_pct: top.share_pct,
                      commission_pct: top.commission_pct, profit_commission_pct: top.profit_commission_pct, unlimited_reinstatements: top.unlimited_reinstatements,
                      deviations: top.deviations, lines: top.lines }])
                  }}
                  onRemoveLayer={(k) => set('contracts', contracts.filter((_, j) => j !== g.items[k].i))}
                  onRemove={() => set('contracts', contracts.filter((_, j) => !mine.has(j)))} />
              )
            })}
          </div>
        )}
      </Card>

      <div className="flex flex-wrap items-end justify-end gap-3">
        {extra}
        <Button type="submit" disabled={saving} icon={<Save size={15} />}>{saving ? 'Saving…' : saveLabel}</Button>
      </div>
    </form>
  )
}
