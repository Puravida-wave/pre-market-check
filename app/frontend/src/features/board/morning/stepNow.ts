import type { AgentsStatus } from './agentsStatus'

/** The four steps of the morning, in order. */
export type StepName = 'checks' | 'agents' | 'decide' | 'hold'

/** What the steps stand at, as the server says it: whether the checks ran, where the agents are, and how many drafts and markets wait for a person. */
interface Standing {
  checked: boolean
  agents: AgentsStatus['kind']
  /** The rows of the server's own list of what waits, or null while it is not read. */
  waiting: number | null
  /** The markets that are due and not decided, or null when the server could not say which are decided. */
  due: number | null
}

/** The step a person is at: the first one that is not done and has something for them to do. Null when every step is done. */
export function stepNow({ checked, agents, waiting, due }: Standing): StepName | null {
  if (!checked) return 'checks'
  if (agents === 'start' || agents === 'running') return 'agents'
  if (waiting !== null && waiting > 0) return 'decide'
  if (due !== null && due > 0) return 'hold'
  return null
}
