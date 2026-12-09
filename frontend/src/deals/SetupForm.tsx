// The submission setup: deal fields plus the structure editor (programs -> contracts -> layers). Used by
// "New deal" and the deal screen. The AI can pre-fill it from the broker email (every AI value is marked
// until a person touches it), and the closest past contracts in the database (to the contract being
// edited) are offered on the side: using one copies its whole deal as the starting point.
import { Copy, History, Layers, Plus, Save, Sparkles, Trash2, X } from 'lucide-react'
import { useEffect, useMemo, useState, type FormEvent, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { fetchRenewalTemplate, useCedents, useContractCandidates, useDealReference, useDealRules, useExtractSubmission, type ContractCandidateQuery } from '../api/dealHooks'
import type { Cedent, ContractCandidate, ContractIn, CountryCode, DealExtraction, DealFields, ExtractedContract, ExtractedDeal, LayerIn, LineOfBusiness, ProgramIn } from '../api/types'
import { Button, Card, ErrorBox, inputClass, Pill } from '../components/ui'
import { useDealViewer } from './context'
import { contractLabel } from './contracts'
import { CURRENCIES, DECISION_LABEL, LINES, short, STATUS_STYLE, STRUCTURE_LABEL_SHORT, STRUCTURES } from './labels'

const newLayer = (layer: number, share_pct = 10): LayerIn => ({ layer, limit_amount: 0, retention_amount: 0, premium_amount: 0, share_pct })

const newContract = (cedent = '', countries: CountryCode[] = [], currency: ContractIn['currency'] = 'EUR'): ContractIn => ({
  cedent, sap_number: null, structure: 'xl_cat', currency, countries: [...countries], commission_pct: null, profit_commission_pct: null,
  unlimited_reinstatements: false, deviations: null, layers: [newLayer(1)],
})

const newProgram = (name = '', lines: LineOfBusiness[] = [], contract?: ContractIn): ProgramIn => ({ name, lines, contracts: contract ? [contract] : [] })

/** What the AI read, as one program: the rows of the same structure become one contract with its layers. */
function fromExtracted(x: ExtractedDeal): ProgramIn {
  const contracts: ContractIn[] = []
  x.contracts.forEach((c: ExtractedContract) => {
    const structure = c.structure ?? 'xl_cat'
    let contract = contracts.find((k) => k.structure === structure)
    if (!contract) {
      contract = {
        ...newContract(x.cedent ?? '', x.countries, c.currency ?? 'EUR'), structure, layers: [],
        commission_pct: c.commission_pct, profit_commission_pct: c.profit_commission_pct,
        unlimited_reinstatements: c.unlimited_reinstatements ?? false, deviations: c.deviations,
      }
      contracts.push(contract)
    }
    contract.layers!.push({ layer: c.layer ?? contract.layers!.length + 1, limit_amount: c.limit_amount ?? 0, retention_amount: c.retention_amount ?? 0,
      premium_amount: c.premium_amount ?? 0, share_pct: c.share_pct ?? 10 })
  })
  for (const c of contracts) c.layers!.sort((a, b) => (a.layer ?? 1) - (b.layer ?? 1))
  const lines = x.line_of_business ? [x.line_of_business] : []
  return { name: x.line_of_business ?? x.name ?? 'Main', lines, contracts: contracts.length ? contracts : [newContract(x.cedent ?? '', x.countries)] }
}

const AiTag = () => <Pill className="bg-ai-soft px-1.5 py-0 text-[10px] text-ai">AI · check</Pill>
const CopiedTag = () => <Pill className="bg-amber-50 px-1.5 py-0 text-[10px] text-amber-800 ring-1 ring-amber-200">copied · check</Pill>

/** Layers copied from a past deal, until someone edits them (an edit makes a new object). */
type Copied = WeakSet<LayerIn>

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
const cell = 'rounded-md border border-line bg-surface px-2 py-1 text-sm focus:border-accent focus:outline-none'
const small = 'flex flex-col gap-0.5 text-[11px] text-muted'

function CountryPicker({ value, onChange, placeholder = 'Pick the countries covered…' }: { value: CountryCode[]; onChange: (v: CountryCode[]) => void; placeholder?: string }) {
  const { data: reference } = useDealReference()
  const names = new Map(reference?.countries.map((c) => [c.code, c.name]))
  return (
    <div className="flex min-h-8 flex-wrap items-center gap-1.5 rounded-md border border-line bg-surface px-2 py-1">
      {value.map((c) => (
        <span key={c} className="inline-flex items-center gap-1 rounded bg-accent-soft px-1.5 py-0.5 text-xs text-accent">
          {names.get(c) ?? c}
          <button type="button" aria-label={`Remove ${names.get(c) ?? c}`} onClick={() => onChange(value.filter((x) => x !== c))}><X size={12} /></button>
        </span>
      ))}
      <select aria-label="Add country" value="" onChange={(e) => e.target.value && onChange([...value, e.target.value as CountryCode])}
        className="min-w-28 flex-1 bg-transparent text-sm text-muted focus:outline-none">
        <option value="">{value.length ? 'Add…' : placeholder}</option>
        {reference?.countries.filter((c) => !value.includes(c.code)).map((c) => <option key={c.code} value={c.code}>{c.name}</option>)}
      </select>
    </div>
  )
}

/** The program's lines of business: one or more. */
function LinePicker({ value, onChange }: { value: LineOfBusiness[]; onChange: (v: LineOfBusiness[]) => void }) {
  return (
    <div className="flex flex-wrap gap-1.5">
      {LINES.map((l) => {
        const on = value.includes(l)
        return (
          <button key={l} type="button" aria-pressed={on} onClick={() => onChange(on ? value.filter((x) => x !== l) : [...value, l])}
            className={`rounded-full px-2.5 py-0.5 text-xs ring-1 ${on ? 'bg-accent text-white ring-accent' : 'bg-surface text-muted ring-line hover:text-ink'}`}>
            {l}
          </button>
        )
      })}
    </div>
  )
}

function cedentHint(name: string, cedents: Cedent[] | undefined): string | null {
  if (!name.trim()) return null
  const c = cedents?.find((x) => x.name === name.trim())
  if (!c) return 'Not on the cedent list: a new cedent at the gate'
  return `${c.tier === 'key' ? 'Key client' : c.tier === 'standard' ? 'Standard client' : 'Other client'}${c.watch_list ? ' · on the watch list' : ''}`
}

/** One layer of a contract: its amounts at 100% and our share. Currency and terms belong to the contract. */
function LayerRow({ x, currency, onChange, onRemove, removable, copied }: {
  x: LayerIn; currency: string; onChange: (x: LayerIn) => void; onRemove: () => void; removable: boolean; copied: boolean
}) {
  const set = <K extends keyof LayerIn>(key: K, value: LayerIn[K]) => onChange({ ...x, [key]: value })
  const amount = (key: 'limit_amount' | 'retention_amount' | 'premium_amount', label: string) => (
    <label className={small}>
      {label}
      <input type="number" min={0} step="any" value={x[key] ?? 0} onChange={(e) => set(key, Number(e.target.value))} className={`${cell} w-32 tabular${copied ? ' border-amber-300 bg-amber-50/60' : ''}`} />
      <span className="tabular">{currency} {short(x[key] ?? 0)}</span>
    </label>
  )
  return (
    <div className="flex flex-wrap items-start gap-3 rounded-md border border-line bg-surface px-3 py-2">
      <label className={small}>
        Layer
        <input type="number" min={1} value={x.layer ?? 1} onChange={(e) => set('layer', Number(e.target.value))} className={`${cell} w-16`} />
      </label>
      {copied && <span className="self-center"><CopiedTag /></span>}
      {amount('limit_amount', 'Limit (100%)')}
      {amount('retention_amount', 'Retention / attachment')}
      {amount('premium_amount', 'Premium EPI (100%)')}
      <label className={small}>
        Our share %
        <input type="number" min={0.01} max={100} step="any" value={x.share_pct} onChange={(e) => set('share_pct', Number(e.target.value))} className={`${cell} w-20`} />
      </label>
      {removable && (
        <button type="button" onClick={onRemove} aria-label={`Remove layer ${x.layer}`} className="ml-auto rounded-md p-1.5 text-muted hover:bg-red-50 hover:text-red-600"><Trash2 size={15} /></button>
      )}
    </div>
  )
}

/** A contract: the legal agreement with one cedent. One structure and currency, its terms, the countries
 *  it is exposed to, its SAP number, and its layers (priced, referred and offered together). */
function ContractCard({ c, index, cedents, onChange, onRemove, active, onActivate, copied }: {
  c: ContractIn; index: number; cedents: Cedent[] | undefined; onChange: (c: ContractIn) => void; onRemove: () => void
  active: boolean; onActivate: () => void; copied: Copied
}) {
  const { data: reference } = useDealReference()
  const set = <K extends keyof ContractIn>(key: K, value: ContractIn[K]) => onChange({ ...c, [key]: value })
  const layers = c.layers ?? []
  const setLayers = (next: LayerIn[]) => set('layers', next)
  return (
    <div onFocusCapture={onActivate}
      className={`flex flex-col gap-3 rounded-lg border bg-canvas/50 p-3 ${active ? 'border-ai/50 ring-2 ring-ai/20' : 'border-line'}`}>
      <div className="flex flex-wrap items-start gap-3">
        <span className="pt-5 text-xs font-semibold text-muted">Contract {index + 1}</span>
        <label className={`${small} min-w-56 flex-1`}>
          Cedent
          <input required list="cedent-list" value={c.cedent} onChange={(e) => set('cedent', e.target.value)} placeholder="Start typing…" className={`${cell} text-ink`} />
          {cedentHint(c.cedent, cedents) && <span>{cedentHint(c.cedent, cedents)}</span>}
        </label>
        <label className={small}>
          Structure
          <select value={c.structure} onChange={(e) => set('structure', e.target.value as ContractIn['structure'])} className={`${cell} font-medium text-ink`}>
            {STRUCTURES.map((s) => <option key={s} value={s}>{reference?.structure_labels[s] ?? s}</option>)}
          </select>
        </label>
        <label className={small}>
          Currency
          <select value={c.currency} onChange={(e) => set('currency', e.target.value as ContractIn['currency'])} className={cell}>
            {CURRENCIES.map((x) => <option key={x}>{x}</option>)}
          </select>
        </label>
        <label className={small}>
          SAP number
          <input value={c.sap_number ?? ''} onChange={(e) => set('sap_number', e.target.value || null)} placeholder="Renewals: known" className={`${cell} w-32`} />
        </label>
        <button type="button" onClick={onRemove} aria-label={`Remove contract ${index + 1}`} className="ml-auto mt-4 rounded-md p-1.5 text-muted hover:bg-red-50 hover:text-red-600"><Trash2 size={15} /></button>
      </div>
      <div className={small}>
        Countries exposed (usually the underwriter's; add others when the contract covers them)
        <CountryPicker value={c.countries ?? []} onChange={(v) => set('countries', v)} placeholder="Pick the countries…" />
      </div>
      <div className="flex flex-wrap items-end gap-3 border-y border-line py-3">
        <span className="w-full text-[11px] font-semibold tracking-wider text-muted uppercase">Terms (every layer)</span>
        <label className={small}>
          Commission %
          <input type="number" min={0} max={100} step="any" value={c.commission_pct ?? ''} onChange={(e) => set('commission_pct', numberOrNull(e.target.value))} className={`${cell} w-20`} />
        </label>
        <label className={small}>
          Profit comm. %
          <input type="number" min={0} max={100} step="any" value={c.profit_commission_pct ?? ''} onChange={(e) => set('profit_commission_pct', numberOrNull(e.target.value))} className={`${cell} w-20`} />
        </label>
        <label className="flex items-center gap-1.5 pb-1.5 text-xs">
          <input type="checkbox" checked={c.unlimited_reinstatements ?? false} onChange={(e) => set('unlimited_reinstatements', e.target.checked)} className="accent-[var(--color-accent)]" />
          Unlimited reinstatements
        </label>
        <label className={`${small} min-w-60 flex-1`}>
          Deviations from guidelines
          <input value={c.deviations ?? ''} onChange={(e) => set('deviations', e.target.value || null)} placeholder="None" className={cell} />
        </label>
      </div>
      <div className="flex items-center gap-2">
        <span className="text-[11px] font-semibold tracking-wider text-muted uppercase">Layers ({layers.length})</span>
        <Button type="button" variant="ghost" icon={<Plus size={14} />} className="ml-auto py-1 text-xs"
          onClick={() => setLayers([...layers, newLayer((layers.at(-1)?.layer ?? 0) + 1, layers.at(-1)?.share_pct)])}>Add layer</Button>
      </div>
      {layers.map((x, i) => (
        <LayerRow key={x.id ?? i} x={x} currency={c.currency ?? 'EUR'} removable={layers.length > 1} copied={copied.has(x)}
          onChange={(next) => setLayers(layers.map((y, j) => (j === i ? next : y)))}
          onRemove={() => setLayers(layers.filter((_, j) => j !== i))} />
      ))}
    </div>
  )
}

/** A program: contracts (or parts of them) with a common exposure, on one or more lines of business. */
function ProgramCard({ p, index, cedents, defaultCedent, defaultCountries, onChange, onRemove, activeContract, onActivate, copied }: {
  p: ProgramIn; index: number; cedents: Cedent[] | undefined; defaultCedent: string; defaultCountries: CountryCode[]
  activeContract: number | null; onActivate: (contract: number) => void; copied: Copied
  onChange: (p: ProgramIn) => void; onRemove: () => void
}) {
  const contracts = p.contracts ?? []
  const set = <K extends keyof ProgramIn>(key: K, value: ProgramIn[K]) => onChange({ ...p, [key]: value })
  const last = contracts.at(-1)
  return (
    <div className="flex flex-col gap-3 rounded-xl border border-line p-4">
      <div className="flex flex-wrap items-start gap-4">
        <label className={`${small} w-64`}>
          <span className="font-semibold text-ink">Program {index + 1}</span>
          <input required value={p.name} onChange={(e) => set('name', e.target.value)} placeholder="e.g. Property, Motor" className={`${cell} text-ink`} />
        </label>
        <div className={`${small} flex-1`}>
          Lines of business (one or more)
          <LinePicker value={p.lines ?? []} onChange={(v) => set('lines', v)} />
        </div>
        <button type="button" onClick={onRemove} aria-label={`Remove program ${index + 1}`} className="rounded-md p-1.5 text-muted hover:bg-red-50 hover:text-red-600"><Trash2 size={15} /></button>
      </div>
      {contracts.map((c, i) => (
        <ContractCard key={c.id ?? i} c={c} index={i} cedents={cedents} active={activeContract === i} onActivate={() => onActivate(i)} copied={copied}
          onChange={(next) => set('contracts', contracts.map((x, j) => (j === i ? next : x)))}
          onRemove={() => set('contracts', contracts.filter((_, j) => j !== i))} />
      ))}
      <Button type="button" variant="secondary" icon={<Plus size={14} />} className="self-start py-1 text-xs"
        onClick={() => set('contracts', [...contracts, newContract(last?.cedent ?? defaultCedent, last?.countries ?? defaultCountries, last?.currency)])}>
        Add contract to {p.name || `program ${index + 1}`}
      </Button>
    </div>
  )
}

function useDebounced<T>(value: T, ms = 400): T {
  const [debounced, setDebounced] = useState(value)
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), ms)
    return () => clearTimeout(timer)
  }, [value, ms])
  return debounced
}

const firstCedent = (f: DealFields) => f.programs?.flatMap((p) => p.contracts ?? []).find((c) => c.cedent.trim())?.cedent.trim() ?? ''

const MATCH_LABEL: Record<ContractCandidate['matched'][number], string> = {
  cedent: 'cedent', structure: 'structure', name: 'deal name', lines: 'lines', countries: 'countries',
}

/** Moves a date by whole years (29 Feb becomes 28 Feb). */
function shiftYears(date: string | null | undefined, years: number): string | null {
  if (!date || !years) return date ?? null
  const [y, m, d] = date.split('-').map(Number)
  const day = m === 2 && d === 29 ? 28 : d
  return `${y + years}-${String(m).padStart(2, '0')}-${String(day).padStart(2, '0')}`
}

/** "Similar past contracts": the closest contracts in the database to the one being edited (its cedent,
 *  structure, countries, its program's lines and the deal name). Picking one copies its whole deal. */
function PastContractsPanel({ f, active, where, dealId, copiedId, onCopy, side }: {
  f: DealFields; active?: ContractIn; where: string | null; dealId?: string; copiedId: string | null; side: boolean
  onCopy: (template: DealFields, from: ContractCandidate) => void
}) {
  const { person } = useDealViewer()
  const program = f.programs?.find((p) => p.contracts?.includes(active!))
  const key = useDebounced(JSON.stringify({
    name: f.name.trim(), cedent: active?.cedent.trim() ?? firstCedent(f), structure: active?.structure,
    countries: active?.countries ?? [], lines: program?.lines ?? [], exclude: dealId,
  }))
  const query = useMemo(() => JSON.parse(key) as ContractCandidateQuery, [key])
  const { data: candidates, isFetching } = useContractCandidates(person?.email, query)
  const [copying, setCopying] = useState<string | null>(null)
  const [error, setError] = useState<unknown>(null)
  const hasContent = (f.programs ?? []).some((p) => p.contracts?.some((c) => c.cedent.trim() || c.layers?.some((l) => l.limit_amount || l.premium_amount)))
  const copy = async (c: ContractCandidate) => {
    if (!person) return
    if (hasContent && !window.confirm(`Replace the programs and contracts entered so far with deal #${c.deal.number}'s?`)) return
    setCopying(c.deal.id)
    setError(null)
    try {
      onCopy(await fetchRenewalTemplate(c.deal.id, person.email), c)
    } catch (err) {
      setError(err)
    } finally {
      setCopying(null)
    }
  }
  const ready = query.cedent.length >= 3 || query.name.length >= 3
  if (!side && !candidates?.length) return null
  return (
    <section aria-label="Similar past contracts" className={side ? 'flex flex-col gap-3 rounded-xl border border-line bg-surface p-4 shadow-sm' : 'mb-4 rounded-lg border border-ai/30 bg-ai-soft/40 p-3'}>
      <div>
        <p className="flex items-center gap-1.5 text-sm font-semibold text-ai"><History size={15} />Similar past contracts{isFetching && <span className="text-[11px] font-normal text-muted">updating…</span>}</p>
        <p className="mt-0.5 text-[11px] text-muted">
          {where ? <>Like <b className="font-medium text-ink">{where}</b></> : 'Like the deal name'}: cedent, structure, countries, lines and deal name.
          Using one copies its whole deal (every program, contract and layer) into this one.
        </p>
      </div>
      {!ready ? (
        <p className="text-xs text-muted">Enter the deal name or a contract's cedent to see the closest contracts we already have.</p>
      ) : candidates && !candidates.length ? (
        <p className="text-xs text-muted">Nothing similar in the deals you can see{isFetching ? '' : ' yet'}.</p>
      ) : (
        <ol className="flex flex-col gap-2">
          {candidates?.map((c) => {
            const d = c.deal
            const duplicate = c.same_programme && !!f.underwriting_year && d.underwriting_year === f.underwriting_year
            const copied = copiedId === d.id
            return (
              <li key={d.id} className={`flex flex-col gap-1 rounded-lg border p-2.5 text-xs ${copied ? 'border-accent bg-accent-soft/40' : 'border-line bg-canvas/40'}`}>
                <div className="flex items-start justify-between gap-2">
                  <Link to={`/deals/${d.id}`} target="_blank" className="text-sm font-medium hover:text-accent">#{d.number} {d.name}</Link>
                  <span className="shrink-0 rounded bg-ai-soft px-1.5 py-0.5 font-semibold text-ai tabular" title={c.semantic_similarity != null ? `Meaning ${Math.round(c.semantic_similarity * 100)}%` : undefined}>
                    {Math.round(c.score * 100)}%
                  </span>
                </div>
                <p className="text-ink">{contractLabel({ cedent: c.contract.cedent, structure: c.contract.structure, layers: c.contract.layers.map((l) => l.layer) }, true)}</p>
                <p className="text-muted">
                  UWY {d.underwriting_year ?? '–'} · {c.program}{c.contract.lines.length ? ` (${c.contract.lines.join(' + ')})` : ''} · {c.contract.countries.join(', ')}
                  {c.contract.sap_number && ` · ${c.contract.sap_number}`}
                </p>
                <p className="text-muted">
                  {c.contract.currency} {short(c.contract.layers.reduce((n, l) => n + (l.limit_amount ?? 0), 0))} limit · {short(c.contract.layers.reduce((n, l) => n + (l.premium_amount ?? 0), 0))} premium (100%)
                  {d.contract_count > 1 && ` · deal: ${d.contract_count} contracts`}
                </p>
                <div className="flex flex-wrap items-center gap-1">
                  <Pill className={STATUS_STYLE[d.status][0]}>{STATUS_STYLE[d.status][1]}</Pill>
                  {d.cuo_decision && <span className="text-muted">CUO: {DECISION_LABEL[d.cuo_decision].toLowerCase()}</span>}
                  {c.same_programme && <Pill className="bg-accent-soft text-accent">same programme</Pill>}
                  {duplicate && <Pill className="bg-red-50 text-red-700 ring-1 ring-red-200">same year: possible duplicate</Pill>}
                </div>
                {c.matched.length > 0 && <p className="text-[11px] text-muted">Matches: {c.matched.map((m) => MATCH_LABEL[m]).join(', ')}</p>}
                {!duplicate && (
                  <Button type="button" variant="secondary" className="mt-1 self-start py-1 text-xs" icon={<Copy size={13} />} disabled={copying !== null}
                    onClick={() => copy(c)}>{copying === d.id ? 'Copying…' : copied ? 'Copy again' : 'Use for this deal'}</Button>
                )}
              </li>
            )
          })}
        </ol>
      )}
      <p className="text-[11px] text-muted">
        Everything is copied, the deal name included. The underwriting year stays this deal's; the dates (period, quote deadline, pricing due) move to it. Amounts and shares are copied as a starting point and marked <CopiedTag /> until you change them.
        Same programme (same cedent, nearly the same deal name): it becomes this deal's previous year.
      </p>
      <ErrorBox error={error} />
    </section>
  )
}

export default function SetupForm({ initial, onSave, saving, saveLabel = 'Save setup', extra, dealId, defaultCountries = [], side = false, version }: {
  initial: DealFields
  /** May return a promise: the entries count as saved once it resolves. */
  onSave: (fields: DealFields) => void | Promise<unknown>
  saving: boolean
  saveLabel?: string
  /** Rendered above the save button (e.g. the underwriter picker on "New deal"). */
  extra?: ReactNode
  /** The deal being edited (never offered as its own earlier version). */
  dealId?: string
  /** Countries a new contract starts with: the underwriter's. */
  defaultCountries?: CountryCode[]
  /** Similar past contracts in a column on the right ("New deal"); otherwise above the deal fields when there are any. */
  side?: boolean
  /** Changes when the saved deal changes (e.g. its updated_at). The form then shows the saved version,
   *  unless it holds unsaved entries: those are never thrown away (e.g. when the underwriter changes). */
  version?: string
}) {
  const [f, setF] = useState<DealFields>(initial)
  const [saved, setSaved] = useState<DealFields>(initial)  // what the form last loaded or saved: unsaved = differs from it
  const [seen, setSeen] = useState(version)
  if (version !== seen) {
    setSeen(version)
    if (JSON.stringify(f) === JSON.stringify(saved)) {  // nothing unsaved: take the saved deal (with the new ids)
      setF(initial)
      setSaved(initial)
    }
  }
  const [ai, setAi] = useState<Set<string>>(new Set())  // fields the AI filled that nobody has touched yet
  const [extraction, setExtraction] = useState<DealExtraction | null>(null)
  const [copiedFrom, setCopiedFrom] = useState<{ id: string; number: number; year: number | null; renewal: boolean } | null>(null)
  const [copied, setCopied] = useState<Copied>(() => new WeakSet())
  const [active, setActive] = useState<[number, number]>([0, 0])  // the contract being edited: [program, contract]
  const { person } = useDealViewer()
  const extract = useExtractSubmission()
  const { data: cedents } = useCedents()
  const { data: rules } = useDealRules()
  const { data: reference } = useDealReference()
  const set = <K extends keyof DealFields>(key: K, value: DealFields[K]) => {
    setF((prev) => ({ ...prev, [key]: value }))
    setAi((prev) => { const next = new Set(prev); next.delete(key); return next })
  }
  const programs = f.programs ?? []
  const contracts = programs.flatMap((p) => p.contracts ?? [])
  const layerCount = contracts.reduce((n, c) => n + (c.layers?.length ?? 0), 0)
  const knownBroker = !f.broker || rules?.rules.gate?.known_brokers?.includes(f.broker)
  const names = new Map(reference?.countries.map((c) => [c.code, c.name]))
  const summary = {
    cedents: [...new Set(contracts.map((c) => c.cedent.trim()).filter(Boolean))],
    countries: [...new Set(contracts.flatMap((c) => c.countries ?? []))],
    lines: [...new Set(programs.flatMap((p) => p.lines ?? []))],
    sap: contracts.map((c) => c.sap_number).filter(Boolean),
  }
  const activeContract = programs[active[0]]?.contracts?.[active[1]] ?? contracts[0]
  const activeProgram = programs.find((p) => p.contracts?.includes(activeContract!))
  const where = activeContract && activeProgram
    ? `${activeProgram.name || 'program'}, contract ${(activeProgram.contracts ?? []).indexOf(activeContract) + 1} (${[activeContract.cedent.trim(), STRUCTURE_LABEL_SHORT[activeContract.structure ?? 'xl_cat']].filter(Boolean).join(' · ')})`
    : null

  const prefill = () => person && extract.mutate({ by: person.email, text: f.submission_text ?? '' }, {
    onSuccess: (result) => {
      const x = result.extracted
      const patch: Partial<DealFields> = {}
      const filled = new Set<string>()
      for (const key of result.filled) {
        if (key in f && key !== 'programs') {
          (patch as Record<string, unknown>)[key] = (x as Record<string, unknown>)[key]
          filled.add(key)
        }
      }
      if (['cedent', 'countries', 'line_of_business', 'contracts'].some((k) => result.filled.includes(k))) {
        patch.programs = [fromExtracted(x)]
        filled.add('programs')
      }
      setF((prev) => ({ ...prev, ...patch }))
      setAi(filled)
      setExtraction(result)
    },
  })

  /** The whole past deal into this one: name, broker, terms, programs, contracts and layers (amounts as a starting point).
   *  This deal's underwriting year stays (the past dates move to it); only the same programme becomes
   *  this deal's previous year (renewal). */
  const copyFrom = (template: DealFields, from: ContractCandidate) => {
    const pastYear = from.deal.underwriting_year ?? null
    setF((prev) => {
      const year = prev.underwriting_year ?? template.underwriting_year ?? null
      const shift = year && pastYear ? year - pastYear : 0
      return {
        ...template,
        underwriting_year: year,
        inception: shiftYears(from.deal.inception, shift),
        expiry: shiftYears(from.deal.expiry, shift),
        quote_deadline: shiftYears(from.deal.quote_deadline, shift),
        pricing_due_date: shiftYears(from.deal.pricing_due_date, shift),
        submission_text: prev.submission_text || template.submission_text,
        renewal_of: from.same_programme ? template.renewal_of : null,
        new_business: !from.same_programme,
      }
    })
    const marks: Copied = new WeakSet()
    template.programs?.forEach((p) => p.contracts?.forEach((c) => c.layers?.forEach((l) => marks.add(l))))
    setCopied(marks)
    setAi(new Set())
    setActive([0, 0])
    setCopiedFrom({ id: from.deal.id, number: from.deal.number, year: pastYear, renewal: from.same_programme })
  }

  const submit = (e: FormEvent) => {
    e.preventDefault()
    const fields = f
    // Once the server accepted it, the next version from the server replaces it (new contracts get their ids).
    // A failed save keeps it unsaved, so nothing typed is lost.
    Promise.resolve(onSave(fields)).then(() => setSaved(fields), () => {})
  }

  const panel = <PastContractsPanel f={f} active={activeContract} where={where} dealId={dealId} copiedId={copiedFrom?.id ?? null} onCopy={copyFrom} side={side} />

  const form = (
    <form onSubmit={submit} className="flex flex-col gap-4">
      <datalist id="cedent-list">{cedents?.map((c) => <option key={c.name} value={c.name} />)}</datalist>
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
        {!side && panel}
        {copiedFrom ? (
          <p className="mb-4 flex flex-wrap items-center gap-1.5 rounded-lg bg-canvas px-3 py-2 text-xs text-muted">
            <History size={13} />Copied from <Link to={`/deals/${copiedFrom.id}`} target="_blank" className="text-accent hover:underline">#{copiedFrom.number}</Link>
            (UWY {copiedFrom.year ?? '–'}){copiedFrom.renewal ? ', its previous year' : ', a similar deal (not linked as the previous year)'}:
            programs, contracts and layers copied, dates moved to this deal's year. Check the amounts marked <CopiedTag /> and save.
          </p>
        ) : f.renewal_of && (
          <p className="mb-4 flex items-center gap-1.5 rounded-lg bg-canvas px-3 py-2 text-xs text-muted">
            <History size={13} />Renewal of <Link to={`/deals/${f.renewal_of}`} target="_blank" className="text-accent hover:underline">an earlier deal</Link>
          </p>
        )}
        <div className="grid gap-4 md:grid-cols-2">
          <Labeled label="Deal name" ai={ai.has('name')} hint="The contracts the underwriter decides on together">
            <input required value={f.name} onChange={(e) => set('name', e.target.value)} placeholder="e.g. Property Cat XL" className={inputClass} />
          </Labeled>
          <Labeled label="Broker" ai={ai.has('broker')} hint={!knownBroker ? 'Not one of our known brokers: counts as a new broker' : 'Leave empty for direct business'}>
            <input list="broker-list" value={f.broker ?? ''} onChange={(e) => set('broker', e.target.value || null)} className={inputClass} />
            <datalist id="broker-list">{rules?.rules.gate?.known_brokers?.map((b) => <option key={b} value={b} />)}</datalist>
          </Labeled>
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
        {contracts.length > 0 && (
          <dl className="mt-4 grid gap-x-6 gap-y-1 rounded-lg bg-canvas px-3 py-2 text-xs sm:grid-cols-2">
            <div><dt className="inline text-muted">Cedents: </dt><dd className="inline">{summary.cedents.join(', ') || '–'}</dd></div>
            <div><dt className="inline text-muted">Countries (decide who sees the deal): </dt><dd className="inline">{summary.countries.map((c) => names.get(c) ?? c).join(', ') || '–'}</dd></div>
            <div><dt className="inline text-muted">Lines: </dt><dd className="inline">{summary.lines.join(', ') || '–'}</dd></div>
            <div><dt className="inline text-muted">SAP numbers: </dt><dd className="inline">{summary.sap.join(', ') || 'none yet'}</dd></div>
          </dl>
        )}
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

      <Card icon={<Layers size={15} />}
        title={<>Programs and contracts{ai.has('programs') && <AiTag />}<span className="ml-2 font-normal text-muted">{programs.length} program{programs.length === 1 ? '' : 's'} · {contracts.length} contract{contracts.length === 1 ? '' : 's'} · {layerCount} layer{layerCount === 1 ? '' : 's'}</span></>}
        actions={<Button type="button" variant="secondary" icon={<Plus size={14} />} className="py-1 text-xs"
          onClick={() => set('programs', [...programs, newProgram(programs.length ? '' : f.name, [], newContract(firstCedent(f), contracts.at(-1)?.countries ?? defaultCountries, contracts.at(-1)?.currency))])}>Add program</Button>}>
        {programs.length === 0 ? (
          <p className="text-sm text-muted">
            No programs yet. A deal holds one or more <b>programs</b> (a common exposure, one or more lines of business); a program holds
            one or more <b>contracts</b> (one cedent, one structure, its countries and SAP number); a contract has one or more <b>layers</b>.
            A deal needs at least one before it can go through the gate.
          </p>
        ) : (
          <div className="flex flex-col gap-4">
            <p className="text-xs text-muted">
              Each contract is priced on its own (all its layers together), then referred and offered with the rest of the deal.
              The cedents and countries of the contracts decide the gate's client and territory checks and which country offices see the deal.
            </p>
            {programs.map((p, i) => (
              <ProgramCard key={p.id ?? i} p={p} index={i} cedents={cedents} defaultCedent={firstCedent(f)}
                defaultCountries={contracts.at(-1)?.countries ?? defaultCountries} copied={copied}
                activeContract={activeProgram === p ? (p.contracts ?? []).indexOf(activeContract!) : null} onActivate={(c) => setActive([i, c])}
                onChange={(next) => set('programs', programs.map((x, j) => (j === i ? next : x)))}
                onRemove={() => set('programs', programs.filter((_, j) => j !== i))} />
            ))}
          </div>
        )}
      </Card>

      <div className="flex flex-wrap items-end justify-end gap-3">
        {extra}
        <Button type="submit" disabled={saving} icon={<Save size={15} />}>{saving ? 'Saving…' : saveLabel}</Button>
      </div>
    </form>
  )
  if (!side) return form
  return (
    <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_22rem]">
      {form}
      <aside className="lg:sticky lg:top-4 lg:max-h-[calc(100vh-2rem)] lg:overflow-y-auto">{panel}</aside>
    </div>
  )
}
