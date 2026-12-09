// Labels, styles and formatters for the deal module (kept out of component files so fast refresh keeps working).
import type { CuoDecision, Currency, DealFields, DealRole, DealStatus, FileKind, FirstStatus, GateHit, PricingStatus, PricingType, ReviewStatus, Structure } from '../api/types'

export const DEAL_ROLE_LABEL: Record<DealRole, string> = {
  assistant: 'Underwriting assistant',
  underwriter: 'Underwriter',
  cuo: 'CUO',
  admin: 'Admin',
  actuary: 'Pricing actuary',
}

export const DEAL_ROLE_STYLE: Record<DealRole, string> = {
  admin: 'bg-ink text-white',
  cuo: 'bg-ai-soft text-ai',
  underwriter: 'bg-accent-soft text-accent',
  assistant: 'bg-slate-100 text-slate-700',
  actuary: 'bg-teal-50 text-teal-800',
}

/** Contract structures in the unified market shorthand (as the backend's search wording). */
export const STRUCTURE_LABEL_SHORT: Record<Structure, string> = {
  quota_share: 'QS', surplus: 'Spls', xl_per_risk: 'Risk XL', xl_cat: 'Cat XL', stop_loss: 'Stop loss',
}

export const PRICING_TYPE_LABEL: Record<PricingType, string> = {
  roll_forward: 'Roll-forward', standard: 'Standard', in_depth: 'In-depth', summer_study: 'Summer study',
}

export const PRICING_STATUS_STYLE: Record<PricingStatus, [string, string]> = {
  to_assign: ['bg-orange-50 text-orange-700 ring-1 ring-orange-200', 'To assign'],
  repricing: ['bg-violet-50 text-violet-700 ring-1 ring-violet-200', 'Repricing: to prioritise'],
  assigned: ['bg-slate-100 text-slate-700 ring-1 ring-slate-200', 'Assigned'],
  in_progress: ['bg-accent-soft text-accent', 'In progress'],
  completed: ['bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200', 'Pricing completed'],
}

export const FIRST_STATUS_LABEL: Record<FirstStatus, string> = {
  not_started: 'Not started', in_preparation: 'In preparation', handed_over: 'Handed over', done: 'Done',
}

export const REVIEW_STATUS_LABEL: Record<ReviewStatus, string> = {
  waiting: 'Waiting for the hand-over', in_review: 'In review', done: 'Done',
}

export const STATUS_STYLE: Record<DealStatus, [string, string]> = {
  received: ['bg-slate-100 text-slate-700', 'Received'],
  setup: ['bg-accent-soft text-accent', 'Setup in progress'],
  triage_required: ['bg-orange-50 text-orange-700 ring-1 ring-orange-200', 'Triage required'],
  triage_not_required: ['bg-sky-50 text-sky-700 ring-1 ring-sky-200', 'Triage not required'],
  ready_for_pricing: ['bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200', 'Triage completed · Ready for pricing'],
  declined: ['bg-slate-100 text-slate-500 ring-1 ring-slate-200', 'Declined'],
  triage_rejected: ['bg-red-50 text-red-700 ring-1 ring-red-200', 'Triage rejected'],
  referral: ['bg-violet-50 text-violet-700 ring-1 ring-violet-200', 'Referral'],
  offer: ['bg-emerald-50 text-emerald-800 ring-1 ring-emerald-300', 'Offer'],
  written: ['bg-teal-50 text-teal-800 ring-1 ring-teal-200', 'Written'],
  signed: ['bg-emerald-600 text-white', 'Signed'],
  not_taken_up: ['bg-slate-100 text-slate-600 ring-1 ring-slate-300', 'Not taken up'],
}

/** Sent back by the CUO and not resubmitted yet: shown as its own status, not as a triage case. */
export const isSentBack = (deal: { status: DealStatus; cuo_decision?: CuoDecision | null }) =>
  deal.status === 'setup' && deal.cuo_decision === 'sent_back'
export const SENT_BACK_STYLE = 'bg-amber-50 text-amber-800 ring-1 ring-amber-200'

export const DECISION_LABEL: Record<CuoDecision, string> = {
  accepted: 'Accepted',
  accepted_with_conditions: 'Accepted with conditions',
  rejected: 'Rejected',
  sent_back: 'Sent back for rework',
}

export const CATEGORY_LABEL: Record<GateHit['category'], string> = {
  size: 'Size',
  client: 'Client / broker',
  line_territory: 'Line / territory',
  terms: 'Terms',
}

export const FILE_KIND_LABEL: Record<FileKind, string> = {
  slip: 'Slip / submission',
  triangles: 'Triangles',
  historical_losses: 'Historical losses',
  exposures: 'Exposures',
  other: 'Other',
}

export const EMPTY_FIELDS: DealFields = {
  name: '', broker: null, underwriting_year: null, inception: null, expiry: null,
  quote_deadline: null, pricing_due_date: null, multi_year: false, business_type: 'treaty', new_business: true,
  retro: false, submission_text: '', programs: [],
}

export const LINES = [
  'Property', 'Casualty', 'Motor', 'Marine', 'Aviation', 'Engineering', 'Agriculture',
  'Credit & Surety', 'Cyber', 'Life & Health', 'Specialty',
] as const
export const CURRENCIES: Currency[] = ['EUR', 'USD', 'CHF', 'GBP', 'JPY']
export const STRUCTURES: Structure[] = ['quota_share', 'surplus', 'xl_per_risk', 'xl_cat', 'stop_loss']

export const pct = (v: number | null | undefined) => (v == null ? '–' : `${Math.round(v * 100)}%`)
export const days = (v: number | null | undefined) => (v == null ? '–' : `${v.toFixed(1)} d`)
/** The lines to show next to a scope label (it already names a single multi-line contract's lines). */
export const extraLines = (p: { part: string | null; scope: unknown[]; lines: string[]; line_of_business: string | null }) =>
  !p.part && p.scope.length === 1 && p.lines.length > 1 ? '' : p.lines.join(' + ') || p.line_of_business || ''

/** Pricing durations (hours): "45 min", "6.5 h", "1.8 d" (24-hour days). */
export const duration = (h: number | null | undefined) =>
  h == null ? '–' : h < 1 ? `${Math.round(h * 60)} min` : h < 24 ? `${h.toFixed(1)} h` : `${(h / 24).toFixed(1)} d`

/** 12_500_000 -> "12.5m", 250_000 -> "250k". */
export function short(amount: number): string {
  const abs = Math.abs(amount)
  if (abs >= 1e9) return `${(amount / 1e9).toFixed(1)}bn`
  if (abs >= 1e6) return `${(amount / 1e6).toFixed(1)}m`
  if (abs >= 1e3) return `${Math.round(amount / 1e3)}k`
  return amount.toFixed(0)
}

export const money = (amount: number | null | undefined, currency: string) =>
  amount == null ? '–' : `${currency} ${short(amount)}`

export function formatDate(value: string | null | undefined): string {
  if (!value) return '–'
  return new Date(value).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' })
}

// Meetings are held in the desk's time zone (backend settings.deals_timezone), so times show in it too.
export const DESK_TZ = 'Europe/Zurich'
export const WEEKDAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']

/** "Mon 28 Sep, 09:00" in desk time. */
export function formatMeeting(value: string | null | undefined): string {
  if (!value) return '–'
  return new Date(value).toLocaleString('en-GB', { timeZone: DESK_TZ, weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
}

/** An ISO time as 'YYYY-MM-DDTHH:MM' in desk time, for a datetime-local input. */
export function toDeskInput(value: string): string {
  const parts = Object.fromEntries(new Intl.DateTimeFormat('en-CA', {
    timeZone: DESK_TZ, year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
  }).formatToParts(new Date(value)).map((p) => [p.type, p.value]))
  return `${parts.year}-${parts.month}-${parts.day}T${parts.hour}:${parts.minute}`
}

/** Whole days from today to a date (negative: in the past). */
export function daysUntil(value: string): number {
  const today = new Date()
  today.setHours(0, 0, 0, 0)
  return Math.round((new Date(`${value}T00:00:00`).getTime() - today.getTime()) / 86_400_000)
}
