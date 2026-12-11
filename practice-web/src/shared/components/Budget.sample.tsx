import { Budget } from './PathReport'
import { PATH_EXAMPLE } from './pathExample'

/** Copy this: what the run spent of its budget: calls, minutes and the most repeated call. */
export function BudgetSample() {
  return <Budget b={PATH_EXAMPLE.budget} />
}
