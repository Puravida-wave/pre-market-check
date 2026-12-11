import type { Running } from '../../../api/live'
import type { Morning } from '../../../api/morning'

/** The kinds of process that are the agents at work: a run of the agents, and a recheck, which starts the lead again. */
const AGENT_KINDS: readonly Running['kind'][] = ['agents', 'recheck']

/** Where the agents stand, as the server says it: working (with the process), not started, done (and when), or something it says in its own words. */
export type AgentsStatus =
  | { kind: 'running'; running: Running }
  | { kind: 'start' }
  | { kind: 'done'; at: string | null }
  | { kind: 'said'; words: string }

/**
 * Where the agents stand: what runs now (`GET /live`) first, else the morning's own word for the agent stage (`agent` of `GET /morning`). A state that
 * is neither not started nor ran (off, unavailable, over budget) is said in the server's words, whole.
 */
export function agentsStatus(agent: Morning['agent'], running: readonly Running[] | undefined): AgentsStatus {
  const working = running?.find((one) => AGENT_KINDS.includes(one.kind))
  if (working !== undefined) return { kind: 'running', running: working }
  if (agent.state === 'not_started') return { kind: 'start' }
  if (agent.state === 'ran') return { kind: 'done', at: agent.at ?? null }
  return { kind: 'said', words: agent.reason }
}
