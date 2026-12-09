import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useCreateDeal, useDealPeople } from '../../api/dealHooks'
import { ErrorBox, PageHeader, inputClass } from '../../components/ui'
import { useDealViewer } from '../context'
import { EMPTY_FIELDS } from '../labels'
import SetupForm from '../SetupForm'

export default function NewDealPage() {
  const { person } = useDealViewer()
  const navigate = useNavigate()
  const create = useCreateDeal()
  const { data: people } = useDealPeople()
  const [underwriter, setUnderwriter] = useState('')
  const underwriters = people?.filter((p) => p.role === 'underwriter') ?? []

  return (
    <div className="flex max-w-7xl flex-col gap-5">
      <PageHeader title="New deal"
        subtitle="Enter what you have: only the deal name is needed to save. On the right: the closest contracts we already have, to start from one. The underwriter reviews the setup and submits it to the gate." />
      <ErrorBox error={create.error} />
      <SetupForm side defaultCountries={underwriters.find((u) => u.email === underwriter)?.countries ?? []} initial={{ ...EMPTY_FIELDS, underwriting_year: new Date().getFullYear() + 1 }} saving={create.isPending} saveLabel="Create deal"
        onSave={(fields) => person && create.mutate(
          { ...fields, by: person.email, underwriter: underwriter || null },
          { onSuccess: (deal) => navigate(`/deals/${deal.id}`) },
        )}
        extra={(
          <label className="flex flex-col gap-1 text-sm">
            <span className="font-medium">Underwriter</span>
            <select value={underwriter} onChange={(e) => setUnderwriter(e.target.value)} className={`${inputClass} w-72`}>
              <option value="">Pick later</option>
              {underwriters.map((u) => <option key={u.email} value={u.email}>{u.name} ({u.countries.join(', ')})</option>)}
            </select>
          </label>
        )} />
    </div>
  )
}
