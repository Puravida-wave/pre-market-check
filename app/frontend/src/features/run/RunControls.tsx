import { Button } from '@shared/ui/ui'
import { useState } from 'react'
import { agentsWorking, type Pipeline } from '../../api/pipeline'
import { Part } from '../../components/Part'
import { RunAgents } from '../tools/RunAgents'
import { RunChecksButton } from '../tools/RunChecksButton'
import { RecheckDialog } from '../tools/RecheckDialog'
import { ToolProgress } from '../tools/ToolProgress'
import { doing, ONE_AT_A_TIME } from '../tools/toolWords'
import { useTools } from '../tools/useTools'

/**
 * The controls of the run: Run the checks as the main button, then Run the agents and Recheck. While the agents work (a step is at work, as GET
 * /pipeline says), Stop stands in the place of Run the agents. Each opens a dialog that asks the name it runs under; the answer is the
 * block under the buttons, which follows the process each starts and says how it ended.
 */
export function RunControls({ pipeline }: { pipeline: Pipeline }) {
  const tools = useTools()
  const [rechecking, setRechecking] = useState(false)
  const working = agentsWorking(pipeline)
  const busy = tools.busy !== null
  return (
    <Part title="Run" note="Code runs the checks at no cost. The agents use Claude, under the job card's limits, and a person decides what they draft.">
      <div className="dx-actions">
        <RunChecksButton />
        <RunAgents working={working} />
        <Button
          busy={tools.busy === 'recheck'}
          unavailable={busy || working}
          why={working ? 'The agents are working.' : ONE_AT_A_TIME}
          onClick={() => setRechecking(true)}
        >
          {doing(tools.busy, 'recheck', 'Recheck')}
        </Button>
      </div>
      <ToolProgress tools={['checks', 'agents', 'stop', 'recheck']} />
      <RecheckDialog open={rechecking} onClose={() => setRechecking(false)} start={tools.recheck} />
    </Part>
  )
}
