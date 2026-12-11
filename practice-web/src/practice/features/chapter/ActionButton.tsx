import { useState } from 'react'
import { plainMessage } from '../../../shared/api/errors'
import type { TaskAction } from '../../chapters/content'
import { Button, Notice } from '../../../shared/ui/ui'
import { startBlockers } from '../../happened/shared'
import { scrubPaths } from '../../../shared/lib/paths'
import { useLive } from '../../state/live'
import { useSession } from '../../state/session'
import { perform, loadSavedRun } from './actions'

/** The primary button of a task. It runs one thing on the practice day and says in one sentence when it could not. */
export function ActionButton({ action, day }: { action: TaskAction; day: string }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const working = useLive((s) => Boolean(s.agent?.running && s.agent.scenario === day))
  // The hint about the agents comes from the live check of this machine, never from how the last start ended.
  const blocker = useSession((s) => startBlockers(s.ready)?.[0])
  const [saved, setSaved] = useState<string | null>(null)
  const run = async (what: () => Promise<void>, done: string | null) => {
    setBusy(true)
    setError(null)
    setSaved(null)
    try {
      await what()
      setSaved(done)
    } catch (e) {
      setError(plainMessage(e))
    } finally {
      setBusy(false)
    }
  }
  const press = () => run(() => perform(action, day), null)
  const blocked = action.kind === 'start' && working
  return (
    <div className="stack-s">
      <div className="row">
        <Button variant="primary" busy={busy} unavailable={blocked} why="The agents are working. Wait until they finish." onClick={() => void press()}>{action.label}</Button>
        {action.kind === 'start' && <Button small busy={busy} unavailable={blocked} why="The agents are working. Wait until they finish." onClick={() => void run(() => loadSavedRun(day), 'The saved run is loaded.')}>Use the saved run</Button>}
      </div>
      {action.kind === 'start' && (blocker
        ? <p className="hint">The agents cannot start on this machine yet. {scrubPaths(blocker.text)} Until then, use the saved run: it is the same morning, run before.</p>
        : <p className="hint">If the run fails or hits a rate limit, use the saved run: it is the same morning, run before.</p>)}
      {saved && <Notice tone="ok">{saved}</Notice>}
      {error && <Notice tone="danger">{error}</Notice>}
    </div>
  )
}
