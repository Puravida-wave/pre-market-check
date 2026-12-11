import { Button } from '@shared/ui/ui'
import { useState } from 'react'
import { StopSchedulerDialog } from './StopSchedulerDialog'
import { doing, ONE_AT_A_TIME } from './toolWords'
import { useTools } from './useTools'

/**
 * Stop the scheduler, with the dialog that asks the name it stops under: the button for a scheduler this App started, as Stop of the agents is for a
 * run of the agents. What the server answers, or refuses, is said as every tool says it. One tool works at a time, and the button says so while another does.
 */
export function StopScheduler() {
  const tools = useTools()
  const [asked, setAsked] = useState(false)
  return (
    <>
      <Button variant="danger" busy={tools.busy === 'scheduler'} unavailable={tools.busy !== null} why={ONE_AT_A_TIME} onClick={() => setAsked(true)}>
        {doing(tools.busy, 'scheduler', 'Stop')}
      </Button>
      <StopSchedulerDialog open={asked} onClose={() => setAsked(false)} />
    </>
  )
}
