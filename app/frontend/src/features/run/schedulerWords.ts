import { hhmm } from '@shared/lib/clock'
import type { Scheduler } from '../../api/scheduler'
import { NOT_RECORDED } from '../../components/NotRecorded'

/**
 * The next job as a sentence: its name and its time in the schedule's own zone as the server wrote it, that none is due, or that the schedule could
 * not be read, so that the next job is not recorded.
 */
export function nextJobWords(scheduler: Scheduler): string {
  if (scheduler.next === null) return `Next job: ${NOT_RECORDED}.`
  const [next] = scheduler.next
  return next === undefined ? 'No job is due.' : `Next: ${next.job}, ${next.local}.`
}

/** Whether the scheduler runs, who started it and from where, and the next job, each as the server said it. An example schedule says it is one. */
export function schedulerWords(scheduler: Scheduler): string {
  const by = scheduler.started_by === null ? '' : ` by ${scheduler.started_by}`
  const at = scheduler.started_at === null ? '' : ` at ${hhmm(scheduler.started_at)}`
  const where = scheduler.ours ? ' from this App' : ', from outside this App'
  const state = scheduler.running ? `On: started${by}${at}${where}.` : 'Off.'
  const example = scheduler.is_example ? ' This is the example schedule, not one a person set.' : ''
  return `${state} ${nextJobWords(scheduler)}${example}`
}

type Job = NonNullable<Scheduler['jobs']>[number]

/** The schedule's own zone as the server named it, or that it is not recorded: a time is never left without one. */
export const zoneWords = (timezone: string | null): string => (timezone === null ? `time zone ${NOT_RECORDED}` : timezone)

/** The most a job may cost, as the server wrote it, after a comma; nothing when the job card names none. */
const upTo = (job: Job): string => (job.max_budget_usd === null ? '' : `, up to ${job.max_budget_usd}`)

/** What a job does with the agents, in the table of the jobs: whether it starts them and what it may cost. */
export const startsWords = (job: Job): string => (job.starts_agents ? `Starts them${upTo(job)}` : 'Not started')

/** A job as the dialog of Start lists it: its name, its time in the schedule's own zone, and whether it starts the agents, and at what cost. */
export const jobLine = (job: Job, timezone: string | null): string => {
  const agents = job.starts_agents ? `starts the agents${upTo(job)}` : 'does not start the agents'
  return `${job.name} at ${job.at} ${zoneWords(timezone)}: ${agents}.`
}
