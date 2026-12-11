import type { StateId } from '../api/types'

/**
 * The seven states the app has words and colours for, in the order the engine lists them. A test holds them to premarket/core/states.py.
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

/** What each state means, in the words of the README, "The seven states". The one place the seven sentences are written: the practice app and the desk's App both read them here. */
export const STATE_MEANING: Record<StateId, string> = {
  completed: 'Done, with supporting evidence.',
  discrepancy: 'Needs investigation.',
  known_explanation: 'Explained by a documented cause.',
  not_yet_due: 'Applies, but its time has not come.',
  not_applicable: 'Does not apply to this market or session.',
  missing_evidence: 'Input absent or unusable.',
  technical_failure: 'The check itself failed to run.',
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
