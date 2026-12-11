import { PathCounts } from '@shared/components/PathReport'
import { Button } from '@shared/ui/ui'
import { useState } from 'react'
import { Part } from '../../components/Part'
import { Unread } from '../../components/Unread'
import { couldNotRead } from '../../lib/problems'
import { ToolProgress } from '../tools/ToolProgress'
import { PathDialog } from './PathDialog'
import type { Evals } from './queries'
import { StartTool } from './StartTool'

/** The path check: what passed and failed, as it counted, with the whole check one press away. A check the server could not read says so. */
export function PathPart({ evals }: { evals: Evals }) {
  const [reading, setReading] = useState(false)
  const { path, problems } = evals
  return (
    <Part title="Path check" note="Whether the run took the steps it should, in their order, and what the guard stopped.">
      {path === null && couldNotRead('path', problems) && <Unread part="path" problems={problems} />}
      {path === null && !couldNotRead('path', problems) && <p className="dx-none">The path check has not run for this day.</p>}
      {path !== null && <PathCounts path={path} />}
      <p className="dx-actions">
        <StartTool tool="path" action="Check the path">
          The code reads the run&apos;s log and checks the path of the run, as ./pm path does: each step on its own line. No AI and no cost.
        </StartTool>
        {path !== null && <Button onClick={() => setReading(true)}>Open the path check</Button>}
      </p>
      <ToolProgress tools={['path']} />
      <PathDialog path={reading ? path : null} onClose={() => setReading(false)} />
    </Part>
  )
}
