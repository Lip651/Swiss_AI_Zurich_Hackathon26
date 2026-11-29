import { ArrowLeft, CheckCircle2, Download, FileUp, Gavel, History, MessageSquare, Paperclip, Send, Trash2, UserCheck, XCircle } from 'lucide-react'
import { useEffect, useState, type ReactNode } from 'react'
import { Link, useParams } from 'react-router-dom'
import {
  dealFileUrl, useDeal, useDealAction, useDealPeople, useDealReference, useDeleteDealFile, useUpdateDeal, useUploadDealFile,
} from '../../api/dealHooks'
import type { CuoDecision, DealDetail, DealFields, FileKind } from '../../api/types'
import { Button, Card, EmptyState, ErrorBox, Field, inputClass, Loading, PageHeader } from '../../components/ui'
import { ActivityList, Countries, Deadline, DealStatusPill, GateCard, MeetingCard, PersonName, PriorityCard } from '../components'
import { useDealViewer } from '../context'
import { useDealCopilot } from '../copilotContext'
import { DECISION_LABEL, FILE_KIND_LABEL, formatDate, money, short } from '../labels'
import SetupForm from '../SetupForm'
import { BriefingCard, PreviousCard, SimilarDealsCard } from '../aiCards'
import DealPricingCard from '../pricing/DealPricingCard'
import OfferCard from '../OfferCard'
import ReferralCard from '../ReferralCard'
import ContractChatCard from '../ContractChat'
import MessageDialog from '../MessageDialog'
import { contractGroups, layersLabel } from '../contracts'

const fieldsOf = (d: DealDetail): DealFields => ({
  name: d.name, cedent: d.cedent, broker: d.broker, countries: d.countries, underwriting_year: d.underwriting_year,
  inception: d.inception, expiry: d.expiry, quote_deadline: d.quote_deadline, multi_year: d.multi_year,
  pricing_due_date: d.pricing_due_date, line_of_business: d.line_of_business, business_type: d.business_type, new_business: d.new_business, retro: d.retro,
  submission_text: d.submission_text, renewal_of: d.renewal_of,
  contracts: d.contracts.map(({ id: _id, limit_share_eur: _l, premium_share_eur: _p, ...c }) => c),
})

// ---------------------------------------------------------------- read-only setup

function SetupSummary({ deal }: { deal: DealDetail }) {
  const { data: reference } = useDealReference()
  const groups = contractGroups(deal.contracts)
  return (
    <>
      <Card title="Submission setup">
        <dl className="grid gap-x-8 md:grid-cols-2">
          <Field label="Cedent">{deal.cedent}</Field>
          <Field label="Broker">{deal.broker ?? 'Direct'}</Field>
          <Field label="Countries"><Countries codes={deal.countries} /></Field>
          <Field label="Line of business">{deal.line_of_business}</Field>
          <Field label="Business">{deal.business_type === 'treaty' ? 'Treaty' : 'Facultative'} · {deal.new_business ? 'new business' : 'renewal'}</Field>
          <Field label="Underwriting year">{deal.underwriting_year}</Field>
          <Field label="Period">{formatDate(deal.inception)} to {formatDate(deal.expiry)}</Field>
          <Field label="Quote deadline"><Deadline date={deal.quote_deadline} /></Field>
          <Field label="Terms">{[deal.multi_year && 'multi-year', deal.retro && 'retrocession'].filter(Boolean).join(', ') || 'standard'}</Field>
        </dl>
      </Card>
      <Card title={<>Contracts ({groups.length}){deal.contracts.length > groups.length && <span className="font-normal text-muted"> · {deal.contracts.length} layers</span>}</>} padded={false}>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[760px] text-left text-sm">
            <thead className="border-b border-line bg-canvas/60 text-[11px] font-semibold tracking-wider text-muted uppercase">
              <tr>
                <th className="py-2 pr-3 pl-4">Layer</th><th className="px-3 py-2">Lines</th><th className="px-3 py-2 text-right">Limit</th>
                <th className="px-3 py-2 text-right">Retention</th><th className="px-3 py-2 text-right">Premium</th><th className="px-3 py-2 text-right">Share</th>
                <th className="px-3 py-2 text-right">@ share (EUR)</th>
              </tr>
            </thead>
            {groups.map((g) => {
              const t = g.layers[0]  // the terms are the contract's, the same on every layer
              const terms = [t.commission_pct != null && `comm. ${t.commission_pct}%`, t.profit_commission_pct != null && `PC ${t.profit_commission_pct}%`,
                t.unlimited_reinstatements && 'unlimited reinstatements'].filter(Boolean).join(' · ')
              return (
                <tbody key={g.structure} className="divide-y divide-line border-b border-line last:border-b-0">
                  <tr className="bg-canvas/40">
                    <td colSpan={7} className="py-2 pr-3 pl-4">
                      <span className="font-medium">{reference?.structure_labels[g.structure] ?? g.structure}</span>
                      <span className="text-xs text-muted"> · {layersLabel(g.layers.map((c) => c.layer))} · terms: {terms || 'none stated'}</span>
                      {t.deviations && <span className="ml-2 text-xs text-orange-700">Deviation: {t.deviations}</span>}
                    </td>
                  </tr>
                  {g.layers.map((c) => (
                    <tr key={c.id}>
                      <td className="py-2 pr-3 pl-6 font-mono">{c.layer}</td>
                      <td className="px-3 py-2 text-xs">{c.lines?.length ? c.lines.join(' + ') : deal.line_of_business}</td>
                      <td className="px-3 py-2 text-right whitespace-nowrap tabular">{money(c.limit_amount, c.currency ?? 'EUR')}</td>
                      <td className="px-3 py-2 text-right whitespace-nowrap tabular">{money(c.retention_amount, c.currency ?? 'EUR')}</td>
                      <td className="px-3 py-2 text-right whitespace-nowrap tabular">{money(c.premium_amount, c.currency ?? 'EUR')}</td>
                      <td className="px-3 py-2 text-right tabular">{c.share_pct}%</td>
                      <td className="px-3 py-2 text-right text-xs text-muted tabular">limit {short(c.limit_share_eur)}<br />premium {short(c.premium_share_eur)}</td>
                    </tr>
                  ))}
                </tbody>
              )
            })}
          </table>
        </div>
      </Card>
      {deal.submission_text && (
        <Card title="Submission text"><p className="text-sm whitespace-pre-line text-slate-700">{deal.submission_text}</p></Card>
      )}
    </>
  )
}

// ---------------------------------------------------------------- workflow actions

function ActionsCard({ deal }: { deal: DealDetail }) {
  const { person } = useDealViewer()
  const { data: people } = useDealPeople()
  const action = useDealAction()
  const [underwriter, setUnderwriter] = useState(deal.underwriter ?? '')
  const [declining, setDeclining] = useState(false)
  const [reason, setReason] = useState('')
  const can = (a: string) => deal.allowed_actions.includes(a)
  if (!person) return null
  const by = person.email
  const eligible = people?.filter((p) => p.role === 'underwriter' && (!deal.countries.length || p.countries.some((c) => deal.countries.includes(c)))) ?? []
  const moves = ['assign', 'submit', 'complete'].some(can)  // a step forward for this person

  return (
    <Card title="Next steps">
      <div className="flex flex-col gap-4 text-sm">
        <ErrorBox error={action.error} />
        {can('assign') && (
          <div className="flex flex-col gap-1.5">
            <p className="font-medium">Underwriter</p>
            <div className="flex gap-2">
              <select aria-label="Underwriter" value={underwriter} onChange={(e) => setUnderwriter(e.target.value)} className={inputClass}>
                <option value="">Choose…</option>
                {eligible.map((u) => <option key={u.email} value={u.email}>{u.name} ({u.countries.join(', ')})</option>)}
              </select>
              <Button variant="secondary" icon={<UserCheck size={14} />} disabled={!underwriter || underwriter === deal.underwriter || action.isPending}
                onClick={() => action.mutate({ dealId: deal.id, action: 'assign', by, underwriter })}>Assign</Button>
            </div>
            <p className="text-xs text-muted">Only underwriters covering one of the deal's countries.</p>
          </div>
        )}
        {can('submit') && (
          <div className="flex flex-col gap-1.5">
            <Button icon={<Send size={14} />} disabled={deal.missing_for_submit.length > 0 || action.isPending}
              onClick={() => action.mutate({ dealId: deal.id, action: 'submit', by })}>Submit to the gate</Button>
            {deal.missing_for_submit.length > 0
              ? <p className="text-xs text-orange-700">Still missing: {deal.missing_for_submit.join(', ')}.</p>
              : <p className="text-xs text-muted">The gate checks the fixed criteria and decides whether a triage with the CUO is required.</p>}
          </div>
        )}
        {!can('submit') && deal.status === 'setup' && person.role === 'assistant' && (
          <p className="text-xs text-muted">When the setup is complete, <PersonName email={deal.underwriter} /> submits it to the gate.</p>
        )}
        {can('complete') && (
          <div className="flex flex-col gap-1.5">
            <Button icon={<CheckCircle2 size={14} />} disabled={action.isPending}
              onClick={() => action.mutate({ dealId: deal.id, action: 'complete', by })}>Mark triage completed</Button>
            <p className="text-xs text-muted">No triage needed: the deal moves to Pricing as "Ready for pricing".</p>
          </div>
        )}
        {can('decline') && !declining && (
          <Button variant="secondary" icon={<XCircle size={14} />} onClick={() => setDeclining(true)}>Decline the deal</Button>
        )}
        {declining && (
          <div className="flex flex-col gap-2 rounded-lg border border-red-200 bg-red-50/50 p-3">
            <label className="flex flex-col gap-1">
              <span className="font-medium">Why are you declining?</span>
              <textarea rows={3} value={reason} onChange={(e) => setReason(e.target.value)} className={inputClass} />
            </label>
            <div className="flex justify-end gap-2">
              <Button variant="ghost" onClick={() => setDeclining(false)}>Cancel</Button>
              <Button variant="danger" disabled={reason.trim().length < 3 || action.isPending}
                onClick={() => action.mutate({ dealId: deal.id, action: 'decline', by, reason }, { onSuccess: () => setDeclining(false) })}>Decline</Button>
            </div>
          </div>
        )}
        {!moves && <p className="text-muted">{waitingOn(deal)}</p>}
      </div>
    </Card>
  )
}

function waitingOn(deal: DealDetail): ReactNode {
  switch (deal.status) {
    case 'received':
    case 'setup': return <>Waiting for the submission setup{deal.underwriter ? <> and <PersonName email={deal.underwriter} /> to submit it</> : ''}.</>
    case 'triage_required': return 'Waiting for the triage discussion with the CUO.'
    case 'triage_not_required': return <>Waiting for <PersonName email={deal.underwriter} /> to complete the triage or decline.</>
    case 'ready_for_pricing': return 'Triage completed. The deal is being priced.'
    case 'referral': return deal.referral_cuo ? 'Every pricing is ready: waiting for the CUO referral.' : 'Every pricing is ready: the underwriter decides the referral.'
    case 'offer': return 'Referral completed: the deal is at the offer.'
    case 'written': return 'Written: waiting for the cedent\'s answer.'
    case 'signed': return deal.sap_registered_at ? 'Signed and registered in SAP.' : 'Signed: to register in SAP.'
    case 'not_taken_up': return deal.sap_registered_at ? 'Not taken up; registered in SAP.' : 'Not taken up: to register in SAP.'
    case 'declined': return `Declined: ${deal.decline_reason ?? ''}`
    case 'triage_rejected': return 'The CUO rejected the triage. The deal is closed.'
  }
}

const DECISIONS: { value: CuoDecision; hint: string }[] = [
  { value: 'accepted', hint: 'Triage completed, ready for pricing' },
  { value: 'accepted_with_conditions', hint: 'Ready for pricing, with conditions recorded' },
  { value: 'sent_back', hint: 'The underwriter reworks the setup and resubmits' },
  { value: 'rejected', hint: 'Final: the deal is closed' },
]

function DecisionCard({ deal }: { deal: DealDetail }) {
  const { person } = useDealViewer()
  const action = useDealAction()
  const [decision, setDecision] = useState<CuoDecision>('accepted')
  const [conditions, setConditions] = useState('')
  const [notes, setNotes] = useState('')
  const needsNotes = decision === 'rejected' || decision === 'sent_back'
  const valid = (decision !== 'accepted_with_conditions' || conditions.trim()) && (!needsNotes || notes.trim())
  if (!person) return null
  return (
    <Card title="Triage decision" icon={<Gavel size={15} />}>
      <div className="flex flex-col gap-3 text-sm">
        <p className="text-xs text-muted">Record the outcome of your discussion with <PersonName email={deal.underwriter} />.</p>
        <div className="flex flex-col gap-1.5">
          {DECISIONS.map((d) => (
            <label key={d.value} className={`flex cursor-pointer items-start gap-2 rounded-lg border px-3 py-2 ${decision === d.value ? 'border-accent bg-accent-soft/50' : 'border-line'}`}>
              <input type="radio" name="decision" checked={decision === d.value} onChange={() => setDecision(d.value)} className="mt-1 accent-[var(--color-accent)]" />
              <span><span className="font-medium">{DECISION_LABEL[d.value]}</span><span className="block text-xs text-muted">{d.hint}</span></span>
            </label>
          ))}
        </div>
        {decision === 'accepted_with_conditions' && (
          <label className="flex flex-col gap-1"><span className="font-medium">Conditions</span>
            <textarea rows={3} value={conditions} onChange={(e) => setConditions(e.target.value)} placeholder="e.g. Max 10% share on layer 2" className={inputClass} />
          </label>
        )}
        <label className="flex flex-col gap-1"><span className="font-medium">Discussion notes{needsNotes ? '' : ' (optional)'}</span>
          <textarea rows={3} value={notes} onChange={(e) => setNotes(e.target.value)} className={inputClass} />
        </label>
        <ErrorBox error={action.error} />
        <Button disabled={!valid || action.isPending} icon={<Gavel size={14} />}
          onClick={() => action.mutate({ dealId: deal.id, action: 'decision', by: person.email, decision, conditions: conditions || null, notes: notes || null })}>
          Record decision
        </Button>
      </div>
    </Card>
  )
}

function DecisionSummary({ deal }: { deal: DealDetail }) {
  if (!deal.cuo_decision) return null
  return (
    <Card title="CUO decision" icon={<Gavel size={15} />}>
      <dl className="text-sm">
        <Field label="Decision">{DECISION_LABEL[deal.cuo_decision]}</Field>
        {deal.cuo_conditions && <Field label="Conditions"><span className="whitespace-pre-line">{deal.cuo_conditions}</span></Field>}
        {deal.cuo_notes && <Field label="Notes"><span className="whitespace-pre-line">{deal.cuo_notes}</span></Field>}
        <Field label="By"><PersonName email={deal.decided_by} />, {formatDate(deal.decided_at)}</Field>
      </dl>
    </Card>
  )
}

// ---------------------------------------------------------------- files

function FilesCard({ deal }: { deal: DealDetail }) {
  const { person } = useDealViewer()
  const upload = useUploadDealFile()
  const remove = useDeleteDealFile()
  const [kind, setKind] = useState<FileKind>('triangles')
  const canUpload = deal.allowed_actions.includes('upload')
  if (!person) return null
  return (
    <Card title={`Cedent data (${deal.files.length})`} icon={<Paperclip size={15} />}>
      <div className="flex flex-col gap-3 text-sm">
        {deal.files.length === 0 && <p className="text-muted">No files. Triangles, historical losses and exposures are optional.</p>}
        <ul className="flex flex-col gap-1.5">
          {deal.files.map((f) => (
            <li key={f.id} className="flex items-center gap-2">
              <a href={dealFileUrl(deal.id, f.id, person.email)} className="flex min-w-0 flex-1 items-center gap-1.5 text-accent hover:underline">
                <Download size={13} className="shrink-0" /><span className="truncate">{f.filename}</span>
              </a>
              <span className="text-[11px] whitespace-nowrap text-muted">{FILE_KIND_LABEL[f.kind]} · {short(f.size)}B</span>
              {canUpload && (
                <button type="button" aria-label={`Remove ${f.filename}`} className="rounded p-1 text-muted hover:text-red-600"
                  onClick={() => remove.mutate({ dealId: deal.id, fileId: f.id, by: person.email })}><Trash2 size={13} /></button>
              )}
            </li>
          ))}
        </ul>
        {canUpload && (
          <div className="flex flex-wrap items-center gap-2">
            <select aria-label="File type" value={kind} onChange={(e) => setKind(e.target.value as FileKind)} className="rounded-lg border border-line bg-surface px-2 py-1.5 text-sm">
              {Object.entries(FILE_KIND_LABEL).map(([k, label]) => <option key={k} value={k}>{label}</option>)}
            </select>
            <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-line px-3 py-1.5 text-sm font-medium hover:bg-canvas">
              <FileUp size={14} />{upload.isPending ? 'Uploading…' : 'Attach file'}
              <input type="file" className="sr-only" accept=".xlsx,.xls,.csv,.pdf,.txt,.docx"
                onChange={(e) => { const file = e.target.files?.[0]; if (file) upload.mutate({ dealId: deal.id, by: person.email, kind, file }); e.target.value = '' }} />
            </label>
          </div>
        )}
        <ErrorBox error={upload.error ?? remove.error} />
      </div>
    </Card>
  )
}

// ---------------------------------------------------------------- page

export default function DealPage() {
  const { dealId = '' } = useParams()
  const { person } = useDealViewer()
  const { data: deal, isLoading, error } = useDeal(dealId, person?.email)
  const update = useUpdateDeal()
  const { setDeal } = useDealCopilot()
  const [messaging, setMessaging] = useState(false)
  // The Copilot answers about the deal on screen.
  const shownId = deal?.id
  const shownNumber = deal?.number
  const shownTitle = deal ? `${deal.cedent} · ${deal.name}` : ''
  useEffect(() => {
    if (shownId && shownNumber != null) setDeal({ id: shownId, number: shownNumber, title: shownTitle })
    return () => setDeal(null)
  }, [shownId, shownNumber, shownTitle, setDeal])

  if (isLoading || !person) return <Loading />
  if (error || !deal) {
    return (
      <EmptyState title="Deal not found">
        It doesn't exist, or it isn't visible to {person.name}: underwriters only see deals covering their countries.
        <p className="mt-3"><Link to="/deals" className="text-accent hover:underline">Back to the deals</Link></p>
      </EmptyState>
    )
  }
  const editable = deal.allowed_actions.includes('edit')

  return (
    <div className="flex flex-col gap-5">
      <Link to="/deals" className="inline-flex items-center gap-1 text-sm text-muted hover:text-accent"><ArrowLeft size={14} />Deals</Link>
      <PageHeader
        title={<>{deal.cedent} · {deal.name}</>}
        subtitle={<>#{deal.number} · UWY {deal.underwriting_year ?? '–'} · Underwriter <PersonName email={deal.underwriter} you={person.email} /> · created by <PersonName email={deal.created_by} />{deal.source === 'demo' && ' · synthetic demo deal'}</>}
        actions={<div className="flex items-center gap-3"><Button variant="secondary" icon={<MessageSquare size={14} />} onClick={() => setMessaging(true)}>Message / escalate</Button><DealStatusPill deal={deal} /></div>}
      />
      {messaging && <MessageDialog deal={deal} onClose={() => setMessaging(false)} />}
      <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_380px]">
        <div className="flex min-w-0 flex-col gap-5">
          <OfferCard key={`offer-${deal.status}`} deal={deal} />
          <ReferralCard key={`${deal.status}-${deal.referral_round}`} deal={deal} />
          <DealPricingCard key={deal.pricing_due_date ?? ''} deal={deal} />
          <ContractChatCard dealId={deal.id} contracts={deal.contracts} />
          <BriefingCard deal={deal} />
          {editable ? (
            <>
              <ErrorBox error={update.error} />
              <SetupForm key={deal.id} dealId={deal.id} initial={fieldsOf(deal)} saving={update.isPending}
                onSave={(fields) => update.mutate({ dealId: deal.id, body: { ...fields, by: person.email } })} />
            </>
          ) : <SetupSummary deal={deal} />}
          <Card title="History" icon={<History size={15} />}><ActivityList activity={deal.activity} /></Card>
        </div>
        <aside className="flex flex-col gap-5">
          <MeetingCard deal={deal} />
          {deal.allowed_actions.includes('decide') ? <DecisionCard deal={deal} /> : <ActionsCard deal={deal} />}
          {deal.allowed_actions.includes('decide') && deal.allowed_actions.includes('decline') && <ActionsCard deal={deal} />}
          <DecisionSummary deal={deal} />
          <PreviousCard deal={deal} />
          <GateCard result={deal.gate_result} preview={deal.gate_preview} />
          <PriorityCard score={deal.priority_score} factors={deal.priority_factors} />
          <SimilarDealsCard deal={deal} />
          <FilesCard deal={deal} />
        </aside>
      </div>
    </div>
  )
}
