// The first actuary shapes what one pricing covers, before the hand-over: merge own pricings of the same
// deal (a multi-line contract or contracts priced together), split into freely named parts, change the type.
import { Combine, Plus, Split, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { useChangePricingType, useMergePricings, useSplitPricing } from '../../api/pricingHooks'
import type { LineOfBusiness, PricingDetail, PricingType } from '../../api/types'
import { Button, Card, ErrorBox, inputClass } from '../../components/ui'
import { useDealViewer } from '../context'
import { PRICING_TYPE_LABEL } from '../labels'

const TYPES: PricingType[] = ['roll_forward', 'standard', 'in_depth', 'summer_study']
type Part = { name: string; lines: LineOfBusiness[] }

export default function ScopeCard({ p }: { p: PricingDetail }) {
  const { person } = useDealViewer()
  const merge = useMergePricings()
  const split = useSplitPricing()
  const changeType = useChangePricingType()
  const [mode, setMode] = useState<'merge' | 'split' | null>(null)
  const [picked, setPicked] = useState<string[]>([])
  const [name, setName] = useState('')
  const multiLine = p.lines.length > 1
  const [parts, setParts] = useState<Part[]>(multiLine
    ? p.lines.map((l) => ({ name: `${l} part`, lines: [l] }))
    : [{ name: '', lines: [] }, { name: '', lines: [] }])
  if (!person) return null
  const mergeable = p.siblings.filter((s) => s.first_actuary === person.email && (s.first_status === 'not_started' || s.first_status === 'in_preparation'))
  const partsValid = parts.length >= 2 && parts.every((x) => x.name.trim()) && new Set(parts.map((x) => x.name.trim().toLowerCase())).size === parts.length

  return (
    <Card title="What this pricing covers" icon={<Combine size={15} />}>
      <div className="flex flex-col gap-3 text-sm">
        <p className="text-xs text-muted">As first actuary you can shape the pricing until you hand it over. Changes are recorded in the history.</p>
        <label className="flex flex-col gap-1">
          <span className="font-medium">Type</span>
          <span className="flex gap-2">
            <select aria-label="Pricing type" value={p.pricing_type ?? ''} disabled={changeType.isPending} className={inputClass}
              onChange={(e) => changeType.mutate({ id: p.id, by: person.email, pricing_type: e.target.value as PricingType })}>
              {TYPES.map((t) => <option key={t} value={t}>{PRICING_TYPE_LABEL[t]}</option>)}
            </select>
          </span>
          <span className="text-[11px] text-muted">Roll-forward drops the reviewer; a reviewed type needs one from the lead.</span>
        </label>
        <ErrorBox error={changeType.error} />
        <div className="flex gap-2">
          <Button variant={mode === 'merge' ? 'primary' : 'secondary'} className="py-1 text-xs" icon={<Combine size={13} />} disabled={!mergeable.length}
            title={mergeable.length ? undefined : 'None of your other pricings of this deal can be merged'} onClick={() => setMode(mode === 'merge' ? null : 'merge')}>
            Merge with…
          </Button>
          <Button variant={mode === 'split' ? 'primary' : 'secondary'} className="py-1 text-xs" icon={<Split size={13} />} onClick={() => setMode(mode === 'split' ? null : 'split')}>
            Split into parts
          </Button>
        </div>

        {mode === 'merge' && (
          <div className="flex flex-col gap-2 rounded-lg border border-line bg-canvas/50 p-3">
            <p className="text-xs text-muted">Price these together in one pricing (e.g. a multi-line contract, or contracts that share a structure). Only your pricings of this deal, before their hand-over.</p>
            {mergeable.map((s) => (
              <label key={s.id} className="flex items-center gap-2">
                <input type="checkbox" checked={picked.includes(s.id)} className="accent-[var(--color-accent)]"
                  onChange={(e) => setPicked(e.target.checked ? [...picked, s.id] : picked.filter((x) => x !== s.id))} />
                P-{s.number} · {s.scope_label} <span className="text-xs text-muted">{s.lines.join(' + ')}</span>
              </label>
            ))}
            <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Name (optional), e.g. Whole programme" className={inputClass} />
            <Button disabled={!picked.length || merge.isPending} onClick={() => merge.mutate({ id: p.id, by: person.email, pricing_ids: picked, part: name || null }, { onSuccess: () => { setMode(null); setPicked([]) } })}>
              Merge {picked.length ? `${picked.length + 1} pricings` : ''}
            </Button>
            <ErrorBox error={merge.error} />
          </div>
        )}

        {mode === 'split' && (
          <div className="flex flex-col gap-2 rounded-lg border border-line bg-canvas/50 p-3">
            <p className="text-xs text-muted">
              Price the {p.scope.length > 1 ? 'contracts' : 'contract'} in parts with your own names. Every part keeps the type and the people; this pricing becomes the first part.
              {multiLine && ' Tick the lines each part covers (none = all).'}
            </p>
            {parts.map((part, i) => (
              <div key={i} className="flex flex-col gap-1 rounded-md bg-surface p-2">
                <span className="flex gap-2">
                  <input value={part.name} onChange={(e) => setParts(parts.map((x, j) => (j === i ? { ...x, name: e.target.value } : x)))}
                    placeholder={`Part ${i + 1}, e.g. Motor TPL`} aria-label={`Part ${i + 1} name`} className={inputClass} />
                  {parts.length > 2 && (
                    <button type="button" aria-label={`Remove part ${i + 1}`} onClick={() => setParts(parts.filter((_, j) => j !== i))} className="rounded p-1 text-muted hover:text-red-600"><Trash2 size={14} /></button>
                  )}
                </span>
                {multiLine && (
                  <span className="flex flex-wrap gap-3 text-xs">
                    {p.lines.map((l) => (
                      <label key={l} className="flex items-center gap-1">
                        <input type="checkbox" checked={part.lines.includes(l)} className="accent-[var(--color-accent)]"
                          onChange={(e) => setParts(parts.map((x, j) => (j === i ? { ...x, lines: e.target.checked ? [...x.lines, l] : x.lines.filter((y) => y !== l) } : x)))} />
                        {l}
                      </label>
                    ))}
                  </span>
                )}
              </div>
            ))}
            <button type="button" onClick={() => setParts([...parts, { name: '', lines: [] }])} className="inline-flex items-center gap-1 self-start text-xs text-accent hover:underline"><Plus size={12} />Add a part</button>
            <Button disabled={!partsValid || split.isPending}
              onClick={() => split.mutate({ id: p.id, by: person.email, parts: parts.map((x) => ({ name: x.name.trim(), lines: x.lines })) }, { onSuccess: () => setMode(null) })}>
              Split into {parts.length} parts
            </Button>
            <ErrorBox error={split.error} />
          </div>
        )}
      </div>
    </Card>
  )
}
