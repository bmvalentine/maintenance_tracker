import type { CoverageType } from '@/api/types'
import { COVERED_BY_OTHERS } from '@/api/types'

export const COVERAGE_LABEL: Record<CoverageType, string> = {
  out_of_pocket: 'Out of pocket',
  manufacturer_warranty: 'Manufacturer warranty',
  recall: 'Recall',
  goodwill: 'Goodwill',
  other: 'Other',
}

/** Presentation order; out-of-pocket leads because it is the default and commonest. */
export const COVERAGE_ORDER: CoverageType[] = [
  'out_of_pocket',
  'manufacturer_warranty',
  'recall',
  'goodwill',
  'other',
]

/**
 * A campaign or repair-order number only means something when a manufacturer or
 * dealer was involved, so the field is hidden for the other coverage types (§7).
 * These are also the types that default the cost to zero.
 */
export function coveredBySomeoneElse(coverage: CoverageType): boolean {
  return COVERED_BY_OTHERS.includes(coverage)
}
