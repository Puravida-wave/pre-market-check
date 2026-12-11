import { useState } from 'react'
import type { SetLimit, LimitChange } from './useLimitChange'
import { EMPTY_BOX } from './limitWords'
import type { Limit } from './types'

export type Step = 'fill' | 'check'

/**
 * The two steps of changing a limit: fill in the new value and a reason, then check the old and the new value side by side and set it under your own
 * name. The server has the last word: when it refuses, its sentence stands beside the field and the form is back at the first step. What the part says
 * afterwards is what the server answered, not what was typed.
 */
export function useLimitForm(limit: Limit, by: string, change: LimitChange, send: (set: SetLimit) => void) {
  const [value, setValue] = useState('')
  const [why, setWhy] = useState('')
  const [chosen, setChosen] = useState<Step>('fill')
  const [empty, setEmpty] = useState(false)
  const typed = value.trim()
  // A refusal belongs to this form only when it was for this limit; the part forgets it when the form is closed, so that the next one starts clean.
  const refusal = change.isError && change.variables.limit.key === limit.key ? change.error.message : null
  const step: Step = refusal === null ? chosen : 'fill'
  const problem = empty ? EMPTY_BOX : refusal

  const review = () => {
    setEmpty(typed === '')
    if (typed === '') return
    change.reset()
    setChosen('check')
  }
  // A second press, or Enter, while the first is on its way sends nothing more.
  const set = () => {
    if (!change.isPending) send({ limit, value: typed, by, why: why.trim() })
  }
  const back = () => setChosen('fill')
  return { value, setValue, why, setWhy, step, problem, typed, busy: change.isPending, review, set, back }
}
