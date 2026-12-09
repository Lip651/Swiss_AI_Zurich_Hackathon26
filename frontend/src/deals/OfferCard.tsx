// The offer phase on the deal page: our share at each step per layer of every contract, and the next step
// for the underwriter: quote (optional) -> FOTs -> repricing per FOTs / write -> cedent's answer -> SAP.
import { Download, FileCheck2, Handshake } from 'lucide-react'
import { Fragment, useState } from 'react'
import { sapExportUrl, useDealAction } from '../api/dealHooks'
import { usePricings } from '../api/pricingHooks'
import type { DealDetail, Layer } from '../api/types'
import { Button, Card, ErrorBox, inputClass } from '../components/ui'
import { Deadline, PersonName } from './components'
import { useDealViewer } from './context'
import { contractLabel, dealContracts, refOf } from './contracts'
import { formatDate } from './labels'

const OFFER_STATUSES = ['offer', 'written', 'signed', 'not_taken_up']
type Step = 'quote' | 'fots' | 'write' | 'response'
const pct = (v: number | null | undefined) => (v == null ? '–' : `${v}%`)
const allLayers = (deal: DealDetail): Layer[] => dealContracts(deal).flatMap((c) => c.layers)

/** One share input per layer (%), grouped by contract, prefilled. */
function Shares({ deal, value, onChange }: { deal: DealDetail; value: Record<string, string>; onChange: (v: Record<string, string>) => void }) {
  return (
    <div className="flex flex-col gap-2">
      {dealContracts(deal).map((c) => (
        <div key={c.id} className="flex flex-wrap items-end gap-3">
          <span className="w-56 pb-1.5 text-xs font-medium">{c.cedent} · {contractLabel(refOf(c))}</span>
          {c.layers.map((x) => (
            <label key={x.id} className="flex flex-col gap-0.5 text-[11px] text-muted">
              Layer {x.layer} (%)
              <input type="number" min={0} max={100} step="any" value={value[x.id] ?? ''} onChange={(e) => onChange({ ...value, [x.id]: e.target.value })}
                className="w-24 rounded-md border border-line bg-surface px-2 py-1 text-sm tabular" />
            </label>
          ))}
        </div>
      ))}
    </div>
  )
}

function StepForm({ deal, step, onDone }: { deal: DealDetail; step: Step; onDone: () => void }) {
  const { person } = useDealViewer()
  const action = useDealAction()
  const layers = allLayers(deal)
  const prefill = (pick: (x: Layer) => number | null | undefined) =>
    Object.fromEntries(layers.map((x) => [x.id, String(pick(x) ?? x.share_pct)]))
  const [shares, setShares] = useState<Record<string, string>>(
    step === 'quote' ? prefill((x) => x.quoted_share) : step === 'fots' ? prefill((x) => x.fot_share ?? x.quoted_share)
      : step === 'write' ? prefill((x) => x.fot_share ?? x.quoted_share) : prefill((x) => x.written_share))
  const [note, setNote] = useState('')
  const [deadline, setDeadline] = useState(deal.offer_deadline ?? '')
  if (!person) return null
  const entries = Object.entries(shares).filter(([, v]) => v !== '').map(([layer_id, v]) => ({ layer_id, share: Number(v) }))
  const every = entries.length === layers.length
  const valid = (step === 'write' || step === 'response') ? every : true
  // Distinct from the buttons that open the forms, so a second click never closes the form by mistake.
  const label = { quote: 'Save the quotation', fots: 'Save the FOTs', write: 'Write at these shares', response: 'Save the signed line' }[step]
  const submit = (list = entries) => action.mutate(
    { dealId: deal.id, action: step, by: person.email, shares: list, note: note || null, offer_deadline: step === 'fots' ? deadline || null : undefined },
    { onSuccess: onDone })
  return (
    <div className="flex flex-col gap-2 rounded-lg border border-line bg-canvas/50 p-3">
      <p className="text-xs text-muted">
        {step === 'quote' && 'Our quoted share per layer (no prices: they stay in the workbooks).'}
        {step === 'fots' && 'The share the broker offers us per layer in the firm order terms, and when we must respond.'}
        {step === 'write' && 'Our written line per layer of every contract.'}
        {step === 'response' && 'The signed share per layer. 0% everywhere means not taken up.'}
      </p>
      <Shares deal={deal} value={shares} onChange={setShares} />
      {step === 'fots' && (
        <label className="flex items-center gap-2 text-xs">Offer deadline (respond by)
          <input type="date" value={deadline} onChange={(e) => setDeadline(e.target.value)} className="rounded border border-line bg-surface px-2 py-1" />
        </label>
      )}
      {step !== 'response' && <textarea rows={2} value={note} onChange={(e) => setNote(e.target.value)} placeholder="Note (optional)" className={inputClass} />}
      <ErrorBox error={action.error} />
      <div className="flex flex-wrap gap-2">
        <Button disabled={!valid || action.isPending} onClick={() => submit()}>{label}</Button>
        {step === 'response' && (
          <Button variant="secondary" disabled={action.isPending}
            onClick={() => submit(layers.map((x) => ({ layer_id: x.id, share: 0 })))}>Not taken up (0%)</Button>
        )}
      </div>
    </div>
  )
}

/** Confirm the SAP upload: every contract needs its SAP number; those still missing are entered here. */
function SapConfirm({ deal }: { deal: DealDetail }) {
  const { person } = useDealViewer()
  const action = useDealAction()
  const missing = dealContracts(deal).filter((c) => !c.sap_number)
  const [numbers, setNumbers] = useState<Record<string, string>>({})
  if (!person) return null
  const given = missing.map((c) => ({ contract_id: c.id, sap_number: (numbers[c.id] ?? '').trim() })).filter((s) => s.sap_number)
  return (
    <div className="flex flex-col gap-2">
      {missing.length > 0 && (
        <div className="flex flex-col gap-1.5 text-xs">
          <span className="text-muted">SAP number of each contract (required to confirm):</span>
          {missing.map((c) => (
            <label key={c.id} className="flex items-center gap-2">
              <span className="w-64">{c.program}: {contractLabel(refOf(c), true)}</span>
              <input value={numbers[c.id] ?? ''} onChange={(e) => setNumbers({ ...numbers, [c.id]: e.target.value })} placeholder="SAP number"
                className="w-36 rounded border border-line bg-surface px-2 py-1" />
            </label>
          ))}
        </div>
      )}
      <Button className="self-start" disabled={action.isPending || given.length < missing.length}
        onClick={() => action.mutate({ dealId: deal.id, action: 'sap_registered', by: person.email, sap_numbers: given })}>
        Confirm: uploaded to SAP
      </Button>
      <ErrorBox error={action.error} />
    </div>
  )
}

function FotRepricingForm({ deal, onDone }: { deal: DealDetail; onDone: () => void }) {
  const { person } = useDealViewer()
  const action = useDealAction()
  const { data: pricings } = usePricings(person ? { as_user: person.email, deal_id: deal.id } : undefined)
  const [picked, setPicked] = useState<string[] | null>(null)
  const [notes, setNotes] = useState('')
  const [due, setDue] = useState('')
  const [referralAgain, setReferralAgain] = useState(false)
  if (!person) return null
  const chosen = picked ?? pricings?.items.map((p) => p.id) ?? []
  const missing = [!chosen.length && 'pick at least one pricing', notes.trim().length < 3 && 'say what changed in the FOTs'].filter(Boolean)
  return (
    <div className="flex flex-col gap-2 rounded-lg border border-amber-300 bg-amber-50/40 p-3 text-xs">
      <p className="text-sm font-medium">Ask for a repricing per FOTs <span className="font-normal text-muted">(not sent yet)</span></p>
      <p className="text-muted">The chosen pricings go back to pricing with the same actuaries. The pricing lead re-prioritises them first, then the actuaries see them under "Repricing". Prioritised against the offer deadline ({deal.offer_deadline ?? 'not set'}).</p>
      {pricings?.items.map((p) => (
        <label key={p.id} className="flex items-center gap-2">
          <input type="checkbox" checked={chosen.includes(p.id)} className="accent-[var(--color-accent)]"
            onChange={(e) => setPicked(e.target.checked ? [...chosen, p.id] : chosen.filter((x) => x !== p.id))} />
          P-{p.number} · {p.scope_label}
        </label>
      ))}
      <label className="flex items-center gap-2">New pricing due date
        <input type="date" value={due} onChange={(e) => setDue(e.target.value)} className="rounded border border-line bg-surface px-2 py-0.5" />
      </label>
      <span className="flex flex-wrap gap-4">
        <label className="flex items-center gap-1.5"><input type="radio" checked={!referralAgain} onChange={() => setReferralAgain(false)} className="accent-[var(--color-accent)]" />Afterwards straight back to the offer</label>
        <label className="flex items-center gap-1.5"><input type="radio" checked={referralAgain} onChange={() => setReferralAgain(true)} className="accent-[var(--color-accent)]" />Afterwards through referral again</label>
      </span>
      <label className="flex flex-col gap-1"><span className="font-medium">What changed in the FOTs (required)</span>
        <textarea rows={2} value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="e.g. Broker offers 15% instead of 10% on layer 2" className={inputClass} />
      </label>
      <ErrorBox error={action.error} />
      <span className="flex flex-wrap items-center gap-3">
        <Button disabled={missing.length > 0 || action.isPending}
          onClick={() => action.mutate({ dealId: deal.id, action: 'fot_reprice', by: person.email, notes, pricing_ids: chosen, due_date: due || null, referral_again: referralAgain }, { onSuccess: onDone })}>
          Send the repricing request
        </Button>
        {missing.length > 0 && <span className="text-amber-700">To send: {missing.join(' and ')}.</span>}
      </span>
    </div>
  )
}

export default function OfferCard({ deal }: { deal: DealDetail }) {
  const { person } = useDealViewer()
  const [open, setOpen] = useState<Step | 'reprice' | null>(null)
  if (!OFFER_STATUSES.includes(deal.status) || !person) return null
  const can = (a: string) => deal.allowed_actions.includes(a)
  const steps: { key: Step | 'reprice'; label: string; primary?: boolean }[] = [
    ...(can('quote') ? [{ key: 'quote' as const, label: deal.quoted_at ? 'Update the quotation' : 'Place a quotation' }] : []),
    ...(can('fots') ? [{ key: 'fots' as const, label: deal.fot_received_at ? 'Update the FOTs' : 'FOTs received', primary: !deal.fot_received_at }] : []),
    ...(can('write') ? [{ key: 'write' as const, label: 'Write the deal', primary: true }] : []),
    ...(can('fot_reprice') ? [{ key: 'reprice' as const, label: 'Repricing per FOTs' }] : []),
    ...(can('response') ? [{ key: 'response' as const, label: "Cedent's answer", primary: true }] : []),
  ]
  return (
    <Card title="Offer" icon={<Handshake size={15} />}>
      <div className="flex flex-col gap-3 text-sm">
        <table className="w-full text-left text-sm">
          <thead className="text-[11px] font-semibold tracking-wider text-muted uppercase">
            <tr><th className="py-1.5">Contract / layer</th><th className="py-1.5 text-right">Quoted</th><th className="py-1.5 text-right">FOTs</th><th className="py-1.5 text-right">Written</th><th className="py-1.5 text-right">Signed</th></tr>
          </thead>
          <tbody className="divide-y divide-line tabular">
            {dealContracts(deal).map((c) => (
              <Fragment key={c.id}>
                <tr><td colSpan={5} className="pt-2 pb-1 text-xs font-medium">{c.program}: {contractLabel(refOf(c), true)}{c.sap_number && <span className="font-normal text-muted"> · SAP {c.sap_number}</span>}</td></tr>
                {c.layers.map((x) => (
                  <tr key={x.id}>
                    <td className="py-1.5 pl-3">Layer {x.layer}</td>
                    <td className="py-1.5 text-right">{pct(x.quoted_share)}</td>
                    <td className="py-1.5 text-right">{pct(x.fot_share)}</td>
                    <td className="py-1.5 text-right">{pct(x.written_share)}</td>
                    <td className={`py-1.5 text-right ${x.signed_share === 0 ? 'text-muted' : 'font-semibold'}`}>{pct(x.signed_share)}</td>
                  </tr>
                ))}
              </Fragment>
            ))}
          </tbody>
        </table>
        <ul className="flex flex-col gap-0.5 text-xs text-muted">
          <li>Quotation: {deal.quoted_at ? <>{formatDate(deal.quoted_at)}{deal.quote_note && ` · ${deal.quote_note}`}</> : 'none (optional)'}</li>
          <li>FOTs: {deal.fot_received_at ? <>{formatDate(deal.fot_received_at)}{deal.fot_note && ` · ${deal.fot_note}`}</> : 'waiting'}</li>
          {deal.offer_deadline && <li className="flex items-center gap-1">Offer deadline: <Deadline date={deal.offer_deadline} /></li>}
          {deal.written_at && <li>Written: {formatDate(deal.written_at)}{deal.write_note && ` · ${deal.write_note}`}</li>}
          {deal.response_at && <li>Cedent's answer: {formatDate(deal.response_at)} · {deal.status === 'signed' ? 'signed line' : 'not taken up'}</li>}
        </ul>

        {steps.length > 0 && (
          <div className="flex flex-wrap gap-2">
            {steps.map((s) => (
              <Button key={s.key} variant={open === s.key ? 'primary' : s.primary ? 'primary' : 'secondary'} className={open && open !== s.key ? 'opacity-70' : ''}
                onClick={() => setOpen(open === s.key ? null : s.key)}>{s.label}</Button>
            ))}
          </div>
        )}
        {open && open !== 'reprice' && <StepForm key={open} deal={deal} step={open} onDone={() => setOpen(null)} />}
        {open === 'reprice' && <FotRepricingForm deal={deal} onDone={() => setOpen(null)} />}
        {deal.status === 'offer' && !deal.fot_received_at && <p className="text-xs text-muted">With or without a quotation, the FOTs arrive next: then write, reprice per FOTs, or decline.</p>}

        {(deal.status === 'signed' || deal.status === 'not_taken_up') && (
          <div className="flex flex-col gap-2 border-t border-line pt-3">
            <p className="flex items-center gap-1.5 font-medium"><FileCheck2 size={15} />SAP</p>
            {deal.sap_registered_at
              ? <p className="text-xs text-emerald-700">Registered in SAP by <PersonName email={deal.sap_registered_by} />, {formatDate(deal.sap_registered_at)}.</p>
              : <p className="text-xs text-muted">The conditions go to SAP{deal.status === 'not_taken_up' ? ' (with a 0% share)' : ''}: download the export, upload it, then confirm.</p>}
            <a href={sapExportUrl(deal.id, person.email)} className="inline-flex items-center gap-1.5 self-start rounded-lg border border-line px-3 py-1.5 text-sm font-medium hover:bg-canvas">
              <Download size={14} />SAP export (CSV, one row per layer with the contract's SAP number)
            </a>
            {can('sap') && <SapConfirm deal={deal} />}
          </div>
        )}
      </div>
    </Card>
  )
}
