// A contract = all layers of one structure in a deal (agreed): they go through the flow together.
import type { Structure } from '../api/types'

export type ContractGroup<C> = { structure: Structure; layers: C[] }

/** Layers grouped by structure, in the order the structures first appear, lowest layer first. */
export function contractGroups<C extends { structure: Structure; layer?: number | null }>(contracts: C[]): ContractGroup<C>[] {
  const groups: ContractGroup<C>[] = []
  for (const c of contracts) {
    const g = groups.find((x) => x.structure === c.structure)
    if (g) g.layers.push(c)
    else groups.push({ structure: c.structure, layers: [c] })
  }
  for (const g of groups) g.layers.sort((a, b) => (a.layer ?? 1) - (b.layer ?? 1))
  return groups
}

/** [1] -> 'layer 1', [1, 2, 3] -> 'layers 1-3', [1, 3] -> 'layers 1 + 3' (as the backend's scope labels). */
export function layersLabel(layers: number[]): string {
  const sorted = [...new Set(layers)].sort((a, b) => a - b)
  if (sorted.length === 1) return `layer ${sorted[0]}`
  const contiguous = sorted.every((n, i) => n === sorted[0] + i)
  return contiguous ? `layers ${sorted[0]}-${sorted.at(-1)}` : `layers ${sorted.join(' + ')}`
}
