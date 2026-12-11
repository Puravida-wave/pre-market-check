import { STATE_LABEL, isStateId } from '@shared/lib/states'

/** An outcome of a region's results with its count, in the words of the chips: "discrepancy 6". A state the page does not know is said as given. */
export const outcomeWords = (state: string, count: number): string => {
  const label = isStateId(state) ? STATE_LABEL[state] : state.replace(/_/g, ' ')
  return `${label} ${count}`
}
