import { Button } from '@shared/ui/ui'
import { isRunning, useProcess } from '../../api/processes'
import { usePanels } from '../../app/layout/panels'
import { ProgressBody } from './ProgressBody'
import { RunAgents } from './RunAgents'
import type { ToolName } from './toolWords'
import { useTools } from './useTools'
import './tools.css'

/**
 * The block of a card that holds tool buttons: it follows the process the last tool started (GET /processes/{id}, every second while it runs) and,
 * when it ends, becomes the result: done or failed in words, the steps with what each found, and the way to what it was made. It stays until it is
 * dismissed or the next tool starts. It shows only for the tools its card holds, so each card says its own tool's progress and no other's. While the
 * process is a run of the agents that works, the block holds the one Stop of the agents (the button the Run screen draws), so a run is stopped from
 * where it is followed.
 */
export function ToolProgress({ tools }: { tools: readonly ToolName[] }) {
  const { last, busy, result, process, dismiss } = useTools()
  const { openProcesses } = usePanels()
  const mine = last !== null && tools.includes(last)
  const detail = useProcess(mine ? process : null)
  const stoppable = detail.data !== undefined && detail.data.kind === 'agents' && isRunning(detail.data)
  if (!mine || (busy === null && result === null)) return null
  return (
    <section className="dx-progress" role="status" aria-label="What the last tool said" data-tone={result?.tone}>
      <ProgressBody tool={last} busy={busy !== null} result={result} process={detail.data} />
      <div className="dx-actions">
        {process !== null && <Button small onClick={() => openProcesses(process)}>See what it printed</Button>}
        {stoppable && <RunAgents working />}
        {busy === null && <Button small variant="ghost" onClick={dismiss}>Dismiss</Button>}
      </div>
    </section>
  )
}
