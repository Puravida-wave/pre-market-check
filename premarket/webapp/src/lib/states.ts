import type { StateId } from '../api/types'

/**
 * The seven states the app has words and colours for, in the order the engine lists them. A test holds them to premarket/states.py.
 * The list a screen offers comes from the server (`states` in `GET /api/meta`), through `outcomeStates`.
 */
export const STATE_ORDER: StateId[] = [
  'completed',
  'discrepancy',
  'known_explanation',
  'not_yet_due',
  'not_applicable',
  'missing_evidence',
  'technical_failure',
]

export const STATE_LABEL: Record<StateId, string> = {
  completed: 'completed',
  discrepancy: 'discrepancy',
  known_explanation: 'known explanation',
  not_yet_due: 'not yet due',
  not_applicable: 'not applicable',
  missing_evidence: 'missing evidence',
  technical_failure: 'technical failure',
}

/** What a person has to do about each state. One short sentence, used as a tooltip. */
export const STATE_MEANING: Record<StateId, string> = {
  completed: 'Checked and fine. Nothing to do.',
  discrepancy: 'Checked and wrong. Look into it.',
  known_explanation: 'Wrong, but there is a documented reason. Read the explanation.',
  not_yet_due: 'Its time has not come. Look again later.',
  not_applicable: 'Does not apply today. Ignore it.',
  missing_evidence: 'The data is not there. Go and get it.',
  technical_failure: 'The check itself could not run. Fix the check.',
}

/** The states a person can choose as an outcome: the server's list, in its order, with any it names that this app has no label for left out. */
export function outcomeStates(fromServer: string[]): StateId[] {
  return fromServer.filter(isStateId)
}

export function isStateId(value: unknown): value is StateId {
  return typeof value === 'string' && (STATE_ORDER as string[]).includes(value)
}

/** States that ask a person to look. The agent works on these. */
export const OPEN_STATES: StateId[] = ['discrepancy', 'missing_evidence', 'technical_failure']
