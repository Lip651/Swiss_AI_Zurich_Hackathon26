import { AlertTriangle, CalendarClock, CalendarDays, Pencil } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useMeetings, useSetMeetingSlot } from '../../api/dealHooks'
import type { Deal, UnderwriterMeeting } from '../../api/types'
import { Button, Card, EmptyState, ErrorBox, Loading, PageHeader } from '../../components/ui'
import { AdhocBooker, Countries, Deadline, PersonName, PriorityMeter } from '../components'
import { useDealViewer } from '../context'
import { formatMeeting, short, WEEKDAYS } from '../labels'
import { cedentsLabel } from '../contracts'

/** booking: the CUO's slot column (time + book / move / cancel); otherwise showSlot shows just the time. */
function AgendaTable({ deals, booking, showSlot }: { deals: Deal[]; booking?: boolean; showSlot?: boolean }) {
  const navigate = useNavigate()
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[820px] text-left text-sm">
        <thead className="text-[11px] font-semibold tracking-wider text-muted uppercase">
          <tr>
            <th className="py-2 pr-3">Priority</th>
            <th className="px-3 py-2">Deal</th>
            <th className="px-3 py-2">Why triage</th>
            <th className="px-3 py-2">Quote deadline</th>
            <th className="px-3 py-2 text-right">Premium @ share</th>
            {(booking || showSlot) && <th className="px-3 py-2">Slot</th>}
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {deals.map((d) => (
            <tr key={d.id} className="cursor-pointer align-top transition hover:bg-accent-soft/40" onClick={() => navigate(`/deals/${d.id}`)}>
              <td className="py-2.5 pr-3 whitespace-nowrap"><PriorityMeter score={d.priority_score} /></td>
              <td className="px-3 py-2.5">
                <p className="font-medium">{cedentsLabel(d)} · {d.name}</p>
                <p className="mt-0.5 flex flex-wrap items-center gap-1.5 text-[11px] text-muted">#{d.number} · <PersonName email={d.underwriter} /> · <Countries codes={d.countries} /></p>
              </td>
              <td className="px-3 py-2.5 text-xs">{d.triage_reasons.join(' · ') || '–'}</td>
              <td className="px-3 py-2.5">
                <Deadline date={d.quote_deadline} />
                {d.meeting_flag && !booking && <span className="text-[11px] font-semibold text-red-700">before this meeting</span>}
              </td>
              <td className="px-3 py-2.5 text-right font-mono text-xs tabular">EUR {short(d.premium_share_eur)}</td>
              {showSlot && !booking && <td className="px-3 py-2.5 text-xs whitespace-nowrap">{formatMeeting(d.next_meeting_at)}</td>}
              {booking && (
                <td className="px-3 py-2.5" onClick={(e) => e.stopPropagation()}>
                  {d.next_meeting_at && <p className="mb-1 text-xs text-muted">{d.meeting_kind === 'ad_hoc' ? 'Ad-hoc' : 'Next 1:1'}: {formatMeeting(d.next_meeting_at)}</p>}
                  <AdhocBooker deal={d} compact />
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function SlotEditor({ meeting, onDone }: { meeting: UnderwriterMeeting; onDone: () => void }) {
  const { person } = useDealViewer()
  const save = useSetMeetingSlot()
  const [weekday, setWeekday] = useState(meeting.underwriter.meeting_weekday ?? 0)
  const [time, setTime] = useState(meeting.underwriter.meeting_time ?? '09:00')
  if (!person) return null
  return (
    <div className="flex flex-wrap items-center gap-2 text-sm" onClick={(e) => e.stopPropagation()}>
      <label className="sr-only" htmlFor={`wd-${meeting.underwriter.email}`}>Weekday</label>
      <select id={`wd-${meeting.underwriter.email}`} value={weekday} onChange={(e) => setWeekday(Number(e.target.value))}
        className="rounded-lg border border-line bg-surface px-2 py-1 text-sm">
        {WEEKDAYS.map((d, i) => <option key={d} value={i}>{d}</option>)}
      </select>
      <label className="sr-only" htmlFor={`tm-${meeting.underwriter.email}`}>Time</label>
      <input id={`tm-${meeting.underwriter.email}`} type="time" value={time} onChange={(e) => setTime(e.target.value)}
        className="rounded-lg border border-line bg-surface px-2 py-1 text-sm" />
      <Button className="py-1 text-xs" disabled={save.isPending}
        onClick={() => save.mutate({ email: meeting.underwriter.email, by: person.email, weekday, time }, { onSuccess: onDone })}>Save</Button>
      <Button variant="ghost" className="py-1 text-xs" onClick={onDone}>Cancel</Button>
      <ErrorBox error={save.error} />
    </div>
  )
}

function WeeklyCard({ meeting, canEdit }: { meeting: UnderwriterMeeting; canEdit: boolean }) {
  const [editing, setEditing] = useState(false)
  const u = meeting.underwriter
  const slot = u.meeting_weekday != null && u.meeting_time ? `every ${WEEKDAYS[u.meeting_weekday]} at ${u.meeting_time}` : 'no weekly slot'
  return (
    <Card
      title={<>{meeting.next_at ? formatMeeting(meeting.next_at) : 'Not scheduled'} · {u.name}</>}
      icon={<CalendarDays size={15} />}
      actions={
        <span className="flex items-center gap-2 text-xs text-muted">
          {u.countries.join(', ')} · {slot}
          {canEdit && !editing && <button type="button" aria-label={`Change ${u.name}'s weekly 1:1`} onClick={() => setEditing(true)} className="rounded p-1 hover:bg-canvas hover:text-ink"><Pencil size={13} /></button>}
        </span>
      }>
      {editing && <div className="mb-3"><SlotEditor meeting={meeting} onDone={() => setEditing(false)} /></div>}
      {meeting.agenda.length
        ? <AgendaTable deals={meeting.agenda} />
        : <p className="text-sm text-muted">Nothing to triage: {u.name.split(' ')[0]} has no deal waiting for this 1:1.</p>}
    </Card>
  )
}

export default function DealMeetingsPage() {
  const { person, role } = useDealViewer()
  const { data, isLoading, error } = useMeetings(person?.email)
  const cuoSide = role === 'cuo' || role === 'admin'
  const busy = data?.weekly.filter((m) => m.agenda.length) ?? []
  const quiet = data?.weekly.filter((m) => !m.agenda.length) ?? []

  return (
    <div className="flex flex-col gap-5">
      <PageHeader title="Triage meetings"
        subtitle={role === 'underwriter'
          ? 'Your weekly 1:1 with the CUO and the deals that will be discussed, highest priority first.'
          : 'Each underwriter meets the CUO once a week, one to one. Triage-required deals go on their underwriter\'s next 1:1, highest priority first. Times are Zurich time.'} />
      <ErrorBox error={error} />
      {isLoading && <Loading />}
      {data && (
        <>
          {data.needs_slot.length > 0 && (
            <Card title={`Deadline before the meeting (${data.needs_slot.length})`} icon={<AlertTriangle size={15} className="text-red-600" />} className="border-red-200">
              <p className="mb-2 text-sm text-muted">
                The quote deadline comes before the meeting where these deals would be discussed. {cuoSide ? 'Book an ad-hoc slot.' : 'The CUO can book an ad-hoc slot.'}
              </p>
              <AgendaTable deals={data.needs_slot} booking={cuoSide} />
            </Card>
          )}
          {data.ad_hoc.length > 0 && (
            <Card title={`Ad-hoc slots (${data.ad_hoc.length})`} icon={<CalendarClock size={15} />}>
              <AgendaTable deals={data.ad_hoc} booking={cuoSide} showSlot />
            </Card>
          )}
          {busy.map((m) => <WeeklyCard key={m.underwriter.email} meeting={m} canEdit={cuoSide} />)}
          {busy.length === 0 && data.ad_hoc.length === 0 && data.needs_slot.length === 0 && (
            <EmptyState icon={<CalendarDays size={28} />} title="No deal waiting for triage">Deals appear here once the gate sends them to triage.</EmptyState>
          )}
          {quiet.length > 0 && (
            <Card title={role === 'underwriter' ? 'Your weekly 1:1 (nothing on the agenda)' : 'Other weekly 1:1s (nothing to triage)'} icon={<CalendarDays size={15} />}>
              <ul className="flex flex-col gap-2 text-sm">
                {quiet.map((m) => <QuietRow key={m.underwriter.email} meeting={m} canEdit={cuoSide} />)}
              </ul>
            </Card>
          )}
        </>
      )}
    </div>
  )
}

function QuietRow({ meeting, canEdit }: { meeting: UnderwriterMeeting; canEdit: boolean }) {
  const [editing, setEditing] = useState(false)
  const u = meeting.underwriter
  return (
    <li className="flex flex-wrap items-center gap-x-3 gap-y-1">
      <span className="w-44 font-medium">{u.name}</span>
      <span className="text-muted">{meeting.next_at ? `Next: ${formatMeeting(meeting.next_at)}` : 'No weekly slot'}</span>
      <span className="text-xs text-muted">{u.countries.join(', ')}</span>
      {canEdit && !editing && <button type="button" aria-label={`Change ${u.name}'s weekly 1:1`} onClick={() => setEditing(true)} className="rounded p-1 text-muted hover:bg-canvas hover:text-ink"><Pencil size={13} /></button>}
      {editing && <SlotEditor meeting={meeting} onDone={() => setEditing(false)} />}
    </li>
  )
}
