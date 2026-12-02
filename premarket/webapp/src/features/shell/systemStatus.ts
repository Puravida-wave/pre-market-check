import type { Schedule, ScheduledRun } from '../../api/types'
import { hhmm } from '../../chapters/clock'

/** The time of a run in the schedule's own zone, "07:00": from its local stamp, else from the UTC time. */
export const timeOf = (run: ScheduledRun): string => /\b(\d\d:\d\d)\b/.exec(run.local ?? '')?.[1] ?? hhmm(run.at)

/** What the top bar says about the system: that it runs by itself and when next, or that nothing is scheduled yet. */
export function systemStatus(schedule: Schedule | null): string {
  if (!schedule?.jobs.length || schedule.is_example) return 'No schedule yet'
  const next = schedule.next[0]
  if (!next) return 'Runs by itself'
  const job = /^before /i.test(next.job) ? next.job.charAt(0).toLowerCase() + next.job.slice(1) : `before ${next.job}`
  return `Runs by itself · next ${timeOf(next) || next.at} ${job}`
}
