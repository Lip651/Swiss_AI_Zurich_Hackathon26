// Shared style tables (kept out of component files so fast refresh keeps working).
const AVATAR_COLORS = [
  'bg-sky-100 text-sky-800', 'bg-emerald-100 text-emerald-800', 'bg-amber-100 text-amber-800',
  'bg-rose-100 text-rose-800', 'bg-violet-100 text-violet-800', 'bg-teal-100 text-teal-800',
  'bg-orange-100 text-orange-800', 'bg-indigo-100 text-indigo-800', 'bg-lime-100 text-lime-800',
]

/** Stable avatar color for a person or team name. */
export function avatarColor(key: string): string {
  let hash = 0
  for (const ch of key) hash = (hash * 31 + ch.charCodeAt(0)) >>> 0
  return AVATAR_COLORS[hash % AVATAR_COLORS.length]
}

export function initials(name: string): string {
  return name.split(/[\s.@]+/).filter(Boolean).slice(0, 2).map((p) => p[0]!.toUpperCase()).join('')
}

/** Chart series colors: dataviz reference slots 1-3, validated (CVD ΔE ≥ 9.2 adjacent). */
export const SERIES = ['#2a78d6', '#eb6834', '#1baf7a'] as const
