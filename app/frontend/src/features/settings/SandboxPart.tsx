import { Button } from '@shared/ui/ui'
import { useState } from 'react'
import { useIsSandbox } from '../../api/meta'
import { Part } from '../../components/Part'
import { ToolDialog } from '../tools/ToolDialog'
import { ToolProgress } from '../tools/ToolProgress'
import { doing } from '../tools/toolWords'
import { useTools } from '../tools/useTools'

const WORKING = 'A tool is working.'

/**
 * The sandbox copy's own tools, shown in sandbox mode only: load the saved run into the copy, with the number check and the path check over it, and
 * make the copy again from the repo, which throws away what was decided in it and so asks for a name first.
 */
export function SandboxPart() {
  const sandbox = useIsSandbox()
  const tools = useTools()
  const [asking, setAsking] = useState(false)
  if (!sandbox) return null
  return (
    <Part title="The sandbox copy" note="The copy holds what the engine needs. Nothing here reaches the desk's own record.">
      <p className="dx-actions">
        <Button busy={tools.busy === 'saved'} unavailable={tools.busy !== null} why={WORKING} onClick={tools.loadSavedRun}>
          {doing(tools.busy, 'saved', 'Load the saved run')}
        </Button>
        <Button variant="danger" busy={tools.busy === 'reset'} unavailable={tools.busy !== null} why={WORKING} onClick={() => setAsking(true)}>
          {doing(tools.busy, 'reset', 'Make the copy again')}
        </Button>
      </p>
      <ToolProgress tools={['saved', 'reset']} />
      <ToolDialog open={asking} title="Make the copy again" action="Make the copy again" tone="danger" onClose={() => setAsking(false)} start={tools.reset}>
        <p>The copy is made again from the repo. What was decided in the old copy goes with it.</p>
      </ToolDialog>
    </Part>
  )
}
