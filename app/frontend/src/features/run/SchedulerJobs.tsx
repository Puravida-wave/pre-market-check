import type { Scheduler } from '../../api/scheduler'
import { DataTable, type TableColumn } from '../../components/DataTable'
import { startsWords, zoneWords } from './schedulerWords'

type Job = NonNullable<Scheduler['jobs']>[number]

const columnsOf = (timezone: Scheduler['timezone']): TableColumn<Job>[] => [
  { head: 'Job', names: true, cell: (job) => job.name },
  { head: `At (${zoneWords(timezone)})`, cell: (job) => job.at },
  { head: 'Steps', cell: (job) => job.steps.join(', ') },
  { head: 'The agents', cell: (job) => startsWords(job) },
]

/**
 * The jobs of the scheduler, each with its time in the schedule's own zone, its steps, and whether it starts the agents and at what cost. A job opens in the
 * panel on the right.
 */
export function SchedulerJobs({ scheduler }: { scheduler: Scheduler }) {
  if (scheduler.jobs === null) return null
  if (scheduler.jobs.length === 0) return <p className="dx-none">No job is written in config/schedule.json.</p>
  return <DataTable<Job> rows={scheduler.jobs} columns={columnsOf(scheduler.timezone)} keyOf={(job) => job.name} opens={{ title: (job) => job.name }} />
}
