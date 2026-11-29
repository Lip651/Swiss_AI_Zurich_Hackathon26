// The offer phase on the deal page: our share at each step per contract, and the next step for the
// underwriter: quote (optional) -> FOTs -> repricing per FOTs / write -> cedent's answer -> SAP.
import { Download, FileCheck2, Handshake } from 'lucide-react'
import { useState } from 'react'
import { sapExportUrl, useDealAction } from '../api/dealHooks'
import { usePricings } from '../api/pricingHooks'
import type { DealDetail } from '../api/types'
import { Button, Card, ErrorBox, inputClass } from '../components/ui'
import { Deadline, PersonName } from './components'
import { useDealViewer } from './context'
import { contractGroups } from './contracts'
import { formatDate, STRUCTURE_LABEL_SHORT } from './labels'

const OFFER_STATUSES = ['offer', 'written', 'signed', 'not_taken_up']
type Step = 'quote' | 'fots' | 'write' | 'response'
const pct = (v: number | null | undefined) => (v == null ? '–' : `${v}%`)

/** One share input per contract (%), prefilled. */
function Shares({ deal, value, onChange }: { deal: DealDetail; value: Record<string, string>; onChange: (v: Record<string, string>) => void }) {
  return (
    <div className="flex flex-wrap gap-3">
      {contractGroups(deal.contracts).flatMap((g) => g.layers).map((c) => (
        <label key={c.id} className="flex flex-col gap-0.5 text-[11px] text-muted">
          {STRUCTURE_LABEL_SHORT[c.structure]} · layer {c.layer} (%)
          <input type="number" min={0} max={100} step="any" value={value[c.id] ?? ''} onChange={(e) => onChange({ ...value, [c.id]: e.target.value })}
            className="w-28 rounded-md border border-line bg-surface px-2 py-1 text-sm tabular" />
        </label>
      ))}
    </div>
  )
}

function StepForm({ deal, step, onDone }: { deal: DealDetail; step: Step; onDone: () => void }) {
  const { person } = useDealViewer()
  const action = useDealAction()
  const prefill = (pick: (c: DealDetail['contracts'][number]) => number | null | undefined) =>
    Object.fromEntries(deal.contracts.map((c) => [c.id, String(pick(c) ?? c.share_pct)]))
  const [shares, setShares] = useState<Record<string, string>>(
    step === 'quote' ? prefill((c) => c.quoted_share) : step === 'fots' ? prefill((c) => c.fot_share ?? c.quoted_share)
      : step === 'write' ? prefill((c) => c.fot_share ?? c.quoted_share) : prefill((c) => c.written_share))
  const [note, setNote] = useState('')
  const [deadline, setDeadline] = useState(deal.offer_deadline ?? '')
  if (!person) return null
  const entries = Object.entries(shares).filter(([, v]) => v !== '').map(([contract_id, v]) => ({ contract_id, share: Number(v) }))
  const every = entries.length === deal.contracts.length
  const valid = (step === 'write' || step === 'response') ? every : true
  // Distinct from the buttons that open the forms, so a second click never closes the form by mistake.
  const label = { quote: 'Save the quotation', fots: 'Save the FOTs', write: 'Write at these shares', response: 'Save the signed line' }[step]
  const submit = (list = entries) => action.mutate(
    { dealId: deal.id, action: step, by: person.email, shares: list, note: note || null, offer_deadline: step === 'fots' ? deadline || null : undefined },
    { onSuccess: onDone })
  return (
    <div className="flex flex-col gap-2 rounded-lg border border-line bg-canvas/50 p-3">
      <p className="text-xs text-muted">
        {step === 'quote' && 'Our quoted share per contract (no prices: they stay in the workbooks).'}
        {step === 'fots' && 'The share the broker offers us per contract in the firm order terms, and when we must respond.'}
        {step === 'write' && 'Our written line per contract.'}
        {step === 'response' && 'The signed share per contract. 0% on every contract means not taken up.'}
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
            onClick={() => submit(deal.contracts.map((c) => ({ contract_id: c.id, share: 0 })))}>Not taken up (0%)</Button>
        )}
      </div>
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
  return (
    <div className="flex flex-col gap-2 rounded-lg border border-line bg-canvas/50 p-3 text-xs">
      <p className="text-muted">The chosen pricings go back to pricing with the same actuaries, prioritised against the offer deadline ({deal.offer_deadline ?? 'not set'}).</p>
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
      <textarea rows={2} value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="What changed in the FOTs (required)" className={inputClass} />
      <ErrorBox error={action.error} />
      <Button className="self-start" disabled={notes.trim().length < 3 || !chosen.length || action.isPending}
        onClick={() => action.mutate({ dealId: deal.id, action: 'fot_reprice', by: person.email, notes, pricing_ids: chosen, due_date: due || null, referral_again: referralAgain }, { onSuccess: onDone })}>
        Ask for a repricing per FOTs
      </Button>
    </div>
  )
}

export default function OfferCard({ deal }: { deal: DealDetail }) {
  const { person } = useDealViewer()
  const action = useDealAction()
  const [open, setOpen] = useState<Step | 'reprice' | null>(null)
  if (!OFFER_STATUSES.includes(deal.status) || !person) return null
  const can = (a: string) => deal.allowed_actions.includes(a)
  const contracts = contractGroups(deal.contracts).flatMap((g) => g.layers)  // layers by contract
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
            <tr><th className="py-1.5">Contract</th><th className="py-1.5 text-right">Quoted</th><th className="py-1.5 text-right">FOTs</th><th className="py-1.5 text-right">Written</th><th className="py-1.5 text-right">Signed</th></tr>
          </thead>
          <tbody className="divide-y divide-line tabular">
            {contracts.map((c) => (
              <tr key={c.id}>
                <td className="py-1.5">{STRUCTURE_LABEL_SHORT[c.structure]} · layer {c.layer}</td>
                <td className="py-1.5 text-right">{pct(c.quoted_share)}</td>
                <td className="py-1.5 text-right">{pct(c.fot_share)}</td>
                <td className="py-1.5 text-right">{pct(c.written_share)}</td>
                <td className={`py-1.5 text-right ${c.signed_share === 0 ? 'text-muted' : 'font-semibold'}`}>{pct(c.signed_share)}</td>
              </tr>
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
            <div className="flex flex-wrap gap-2">
              <a href={sapExportUrl(deal.id, person.email)} className="inline-flex items-center gap-1.5 rounded-lg border border-line px-3 py-1.5 text-sm font-medium hover:bg-canvas">
                <Download size={14} />SAP export (CSV)
              </a>
              {can('sap') && (
                <Button disabled={action.isPending} onClick={() => action.mutate({ dealId: deal.id, action: 'sap_registered', by: person.email })}>
                  Confirm: uploaded to SAP
                </Button>
              )}
            </div>
            <ErrorBox error={action.error} />
          </div>
        )}
      </div>
    </Card>
  )
}
