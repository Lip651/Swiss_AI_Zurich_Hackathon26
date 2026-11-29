// Admin: what the AI features know. The guideline sections (and whether each is embedded), the deals and
// pricings it searches, a test search that returns exactly what the Deal Copilot would retrieve, and
// "Re-sync from files" after editing the roster, cedents or guidelines.
import { BookOpen, CheckCircle2, CircleDashed, Database, RefreshCw, Search } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { useKnowledge, useKnowledgeSearch, useKnowledgeSync } from '../../api/teamHooks'
import { Button, Card, ErrorBox, Loading, PageHeader, Pill } from '../../components/ui'
import { Kpi } from '../components'
import { useDealViewer } from '../context'

export default function KnowledgePage() {
  const { person } = useDealViewer()
  const { data, error, isLoading } = useKnowledge(person?.email)
  const search = useKnowledgeSearch()
  const sync = useKnowledgeSync()
  const [query, setQuery] = useState('')
  const [openRef, setOpenRef] = useState<string | null>(null)
  if (isLoading || !person) return <Loading />
  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (query.trim().length >= 2) search.mutate({ by: person.email, query: query.trim() })
  }
  return (
    <div className="flex flex-col gap-5">
      <PageHeader title="Knowledge base"
        subtitle="What the AI features search: the underwriting guidelines and the deals. The Copilot only ever shows a person the deals they may see."
        actions={<Button variant="secondary" icon={<RefreshCw size={14} className={sync.isPending ? 'animate-spin' : ''} />} disabled={sync.isPending}
          onClick={() => sync.mutate({ by: person.email })}>Re-sync from files</Button>} />
      <ErrorBox error={error ?? sync.error} />
      {sync.data && (
        <p className="rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800 ring-1 ring-emerald-200">
          Re-synced: {sync.data.people} people, {sync.data.cedents} cedents, {sync.data.guidelines} guideline sections, {sync.data.deals_embedded} deals newly embedded.
        </p>
      )}
      {data && (
        <>
          {!data.embeddings_configured && (
            <p className="rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-800 ring-1 ring-amber-200">No embedding model is configured: searches fall back to matching words.</p>
          )}
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Kpi label="Guideline sections" value={`${data.guidelines.filter((g) => g.embedded).length} / ${data.guidelines.length}`} how="Embedded / total. One section per '## ' heading of the guidelines file" />
            <Kpi label="Deals embedded" value={`${data.deals_embedded} / ${data.deals}`} how={`${data.deals_stale} changed since, refreshed on the next AI lookup`} />
            <Kpi label="Pricings embedded" value={`${data.pricings_embedded} / ${data.pricings}`} how="Used to find a contract's earlier pricing by meaning" />
            <Kpi label="Roster" value={`${data.people} people`} how={`${data.cedents} cedents on the master list`} />
          </div>
          <Card title="Test a question" icon={<Search size={15} />}>
            <form onSubmit={submit} className="flex gap-2">
              <label className="sr-only" htmlFor="kb-query">Question</label>
              <input id="kb-query" value={query} onChange={(e) => setQuery(e.target.value)} maxLength={500}
                placeholder="e.g. What is our appetite for cyber? or Alpenland Motor XL"
                className="min-w-0 flex-1 rounded-lg border border-line bg-surface px-3 py-2 text-sm focus:border-accent focus:outline-none" />
              <Button type="submit" icon={<Search size={14} />} disabled={query.trim().length < 2 || search.isPending}>Search</Button>
            </form>
            <p className="mt-2 text-[11px] text-muted">Returns exactly what the Deal Copilot would be given for this question (as the admin, who sees every deal).</p>
            <ErrorBox error={search.error} />
            {search.data && (
              <ul className="mt-3 divide-y divide-line">
                {search.data.length === 0 && <li className="py-3 text-sm text-muted">Nothing relevant: the Copilot would say so instead of guessing.</li>}
                {search.data.map((s) => (
                  <li key={s.ref_id} className="flex flex-col gap-1 py-2.5">
                    <span className="flex flex-wrap items-center gap-2">
                      <Pill className={s.kind === 'guideline' ? 'bg-ai-soft text-ai' : 'bg-accent-soft text-accent'}>[{s.ref_id}]</Pill>
                      {s.deal_id ? <Link to={`/deals/${s.deal_id}`} className="font-medium hover:text-accent">{s.title}</Link> : <span className="font-medium">{s.title}</span>}
                      {s.similarity != null && <span className="font-mono text-xs text-muted tabular">{Math.round(s.similarity * 100)}% similar</span>}
                    </span>
                    <span className="line-clamp-2 text-xs text-muted">{s.snippet}</span>
                  </li>
                ))}
              </ul>
            )}
          </Card>
          <Card title="Underwriting guidelines" icon={<BookOpen size={15} />}
            actions={<span className="flex items-center gap-1 text-xs text-muted"><Database size={12} /><code>{data.guidelines_file}</code></span>}>
            <p className="mb-3 text-xs text-muted">To change them, edit the file and click <strong>Re-sync from files</strong>. The roster (<code>people.yaml</code>) and the cedents (<code>cedents.yaml</code>) in the same folder are reloaded too.</p>
            <ul className="divide-y divide-line">
              {data.guidelines.map((g) => (
                <li key={g.ref_id} className="py-2">
                  <button type="button" onClick={() => setOpenRef(openRef === g.ref_id ? null : g.ref_id)} aria-expanded={openRef === g.ref_id}
                    className="flex w-full items-center gap-2 text-left">
                    {g.embedded ? <CheckCircle2 size={15} className="shrink-0 text-emerald-600" aria-label="Embedded" />
                      : <CircleDashed size={15} className="shrink-0 text-amber-500" aria-label="Not embedded" />}
                    <span className="font-medium">{g.title}</span>
                    <span className="ml-auto font-mono text-[11px] text-muted">{g.ref_id}</span>
                  </button>
                  {openRef === g.ref_id && <p className="mt-2 pl-6 text-sm whitespace-pre-line text-ink/80">{g.content}</p>}
                </li>
              ))}
            </ul>
          </Card>
        </>
      )}
    </div>
  )
}
