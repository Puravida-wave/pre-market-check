import { Button } from '@shared/ui/ui'
import { useState } from 'react'
import { useScheduler } from '../../api/scheduler'
import { Part } from '../../components/Part'
import { ReadingLine } from '../../components/ReadingLine'
import { ToolProgress } from '../tools/ToolProgress'
import { doing, ONE_AT_A_TIME } from '../tools/toolWords'
import { useTools } from '../tools/useTools'
import { SchedulerJobs } from './SchedulerJobs'
import { SchedulerDialogs } from './SchedulerDialogs'
import { schedulerWords } from './schedulerWords'

const NOT_OURS = 'It was not started from this App: stop it where it runs.'

/**
 * The scheduler: on or off and who started it, its jobs and their times, the next one, and Start or Stop. A scheduler started elsewhere is stopped
 * where it runs, so Stop is off for it and says why. Each asks the name it runs under; the answer is the block under the button.
 */
export function SchedulerPart() {
  const scheduler = useScheduler()
  const tools = useTools()
  const [opened, setOpened] = useState<'start' | 'stop' | null>(null)
  const got = scheduler.data
  const busy = tools.busy === 'scheduler'
  const working = tools.busy !== null
  return (
    <Part title="Scheduler" note={got === undefined ? undefined : schedulerWords(got)}>
      <ReadingLine query={scheduler} what="the scheduler" />
      {got !== undefined && (
        <>
          {got.problem !== null && <p className="dx-unread">{got.problem}</p>}
          <SchedulerJobs scheduler={got} />
          <p className="dx-actions">
            {got.running
              ? (
                <Button busy={busy} unavailable={!got.ours || working} why={got.ours ? ONE_AT_A_TIME : NOT_OURS} onClick={() => setOpened('stop')}>
                  {doing(tools.busy, 'scheduler', 'Stop')}
                </Button>
              )
              : (
                <Button busy={busy} unavailable={working} why={ONE_AT_A_TIME} onClick={() => setOpened('start')}>
                  {doing(tools.busy, 'scheduler', 'Start')}
                </Button>
              )}
          </p>
          <ToolProgress tools={['scheduler']} />
          <SchedulerDialogs scheduler={got} opened={opened} onClose={() => setOpened(null)} />
        </>
      )}
    </Part>
  )
}
