import type { Scheduler } from '../../api/scheduler'
import { StopSchedulerDialog } from '../tools/StopSchedulerDialog'
import { ToolDialog } from '../tools/ToolDialog'
import { useTools } from '../tools/useTools'
import { jobLine } from './schedulerWords'

interface SchedulerDialogsProps {
  scheduler: Scheduler
  opened: 'start' | 'stop' | null
  onClose: () => void
}

/**
 * The two dialogs of the scheduler. Start says what it does and lists the jobs, each with its time and whether it starts the agents; Stop says that no
 * job runs after it. Each asks the name it runs under.
 */
export function SchedulerDialogs({ scheduler, opened, onClose }: SchedulerDialogsProps) {
  const tools = useTools()
  return (
    <>
      <ToolDialog open={opened === 'start'} title="Start the scheduler" action="Start the scheduler" onClose={onClose} start={tools.startScheduler}>
        <p>
          It runs each job at its time, as ./pm schedule start does, until a person stops it or the App stops. A job that starts the agents uses Claude,
          at the cost its line shows.
        </p>
        {scheduler.jobs !== null && <ul className="plain-list">{scheduler.jobs.map((job) => <li key={job.name}>{jobLine(job, scheduler.timezone)}</li>)}</ul>}
      </ToolDialog>
      <StopSchedulerDialog open={opened === 'stop'} onClose={onClose} />
    </>
  )
}
