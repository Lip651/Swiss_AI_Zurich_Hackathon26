// A deal holds programs; a program holds contracts (one cedent, one structure); a contract has layers.
// Contracts go through the flow one by one (one pricing each, all its layers together).
import type { Contract, DealDetail, LineOfBusiness, ScopeItem, Structure } from '../api/types'
import { STRUCTURE_LABEL_SHORT } from './labels'

/** What screens need to name a contract (from the deal, or from a pricing's scope). */
export type ContractRef = { id: string; cedent: string; structure: Structure; layers: number[]; program: string; lines: LineOfBusiness[] }

/** Every contract of the deal, in program order, with its program. */
export function dealContracts(deal: Pick<DealDetail, 'programs'>): (Contract & { program: string })[] {
  return deal.programs.flatMap((p) => p.contracts.map((c) => ({ ...c, program: p.name })))
}

export const refOf = (c: Contract & { program: string }): ContractRef => ({
  id: c.id, cedent: c.cedent, structure: c.structure, layers: c.layers.map((x) => x.layer ?? 1), program: c.program, lines: c.lines,
})

export const scopeRefs = (scope: ScopeItem[]): ContractRef[] =>
  scope.map((s) => ({ id: s.contract_id, cedent: s.cedent, structure: s.structure, layers: s.layers, program: s.program, lines: s.lines }))

/** 'Cat XL · layers 1-3', with the cedent in front when asked ('Alpenland Versicherung · Cat XL · layers 1-3'). */
export function contractLabel(c: Pick<ContractRef, 'cedent' | 'structure' | 'layers'>, withCedent = false): string {
  const base = `${STRUCTURE_LABEL_SHORT[c.structure]} · ${layersLabel(c.layers)}`
  return withCedent ? `${c.cedent} · ${base}` : base
}

/** [1] -> 'layer 1', [1, 2, 3] -> 'layers 1-3', [1, 3] -> 'layers 1 + 3' (as the backend's scope labels). */
export function layersLabel(layers: number[]): string {
  const sorted = [...new Set(layers)].sort((a, b) => a - b)
  if (sorted.length === 0) return 'no layers'
  if (sorted.length === 1) return `layer ${sorted[0]}`
  const contiguous = sorted.every((n, i) => n === sorted[0] + i)
  return contiguous ? `layers ${sorted[0]}-${sorted.at(-1)}` : `layers ${sorted.join(' + ')}`
}

/** 'Alpenland Versicherung', 'Alpenland Versicherung + Lago Assicurazioni', 'Alpenland Versicherung + 2 more'. */
export function cedentsLabel(deal: { cedent: string; cedents?: string[] }): string {
  const all = deal.cedents?.length ? deal.cedents : [deal.cedent]
  return all.length <= 2 ? all.join(' + ') : `${all[0]} + ${all.length - 1} more`
}
