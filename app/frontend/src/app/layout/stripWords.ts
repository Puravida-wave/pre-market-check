import { hhmm } from '@shared/lib/clock'
import type { Running } from '../../api/live'
import type { Morning } from '../../api/morning'
import type { Scheduler } from '../../api/scheduler'
import { NOT_RECORDED } from '../../components/NotRecorded'
import { secondsWords } from '../../lib/processWords'

type Agent = Morning['agent']

/** The agent stage in words, from the state code gave it. A state the page has no words for is said as the server sent it. */
const AGENT_WORDS: Record<string, string> = {
  ran: 'ran',
  off: 'are off',
  unavailable: 'are unavailable',
  over_budget: 'are over budget',
  not_started: 'have not started',
}

/** What the agents' notes stand at, when they were not written: "have not started", "are off", "ran (saved run)". */
export const agentWords = (agent: Agent): string => `${AGENT_WORDS[agent.state] ?? agent.state.replace(/_/g, ' ')}${agent.saved === true ? ' (saved run)' : ''}`

/** The kinds of process that are the agents at work: a run of the agents, and a recheck, which starts the lead again. */
const AGENT_KINDS: readonly Running['kind'][] = ['agents', 'recheck']

/**
 * What the strip says of the agents' notes. While a process of the agents runs (`GET /live`) they are working, and the seconds the server counted say
 * for how long. Their notes are ready, at the time the server gives, only once the stage has ran: the engine writes a time for every state, so a time
 * alone says nothing. Any other state is said in words.
 */
export function notesWords(agent: Agent, running: readonly Running[] | undefined): string {
  const working = running?.find((one) => AGENT_KINDS.includes(one.kind))
  if (working !== undefined) return `working (${secondsWords(working.seconds)})`
  return agent.state === 'ran' && agent.at !== undefined ? `ready ${hhmm(agent.at)}` : agentWords(agent)
}

/**
 * The next job and its time, in the schedule's own time when the server gave it; "none due" when the schedule lists none, and "not recorded" when it
 * could not be read.
 */
export function nextJob({ next }: Scheduler): string {
  if (next === null) return NOT_RECORDED
  const [first] = next
  return first === undefined ? 'none due' : `${first.job}, ${first.local ?? `${hhmm(first.at)} UTC`}`
}
