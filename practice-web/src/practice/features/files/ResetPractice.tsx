import { useState } from 'react'
import { api } from '../../../shared/api'
import { plainMessage } from '../../../shared/api/errors'
import { Button } from '../../../shared/ui/ui'
import { validateApprover } from '../../../shared/lib/validation'
import { lastName, useName } from '../../state/name'
import { runPracticeDay } from './practiceRun'

/**
 * Puts the practice morning's borrow data back as it came, after one plain question. `onDone` says the data changed, so a table can
 * read it again. It offers a button to run the checks again once the data is back.
 */
export function ResetPractice({ scenario, onDone }: { scenario: string; onDone: () => void }) {
  const [asking, setAsking] = useState(false)
  const [busy, setBusy] = useState(false)
  const [note, setNote] = useState<string | null>(null)
  const [canRun, setCanRun] = useState(false)
  const [by, setBy] = useName()
  const reset = async () => {
    const problem = validateApprover(by)
    if (problem) {
      setNote(problem)
      return
    }
    setBusy(true)
    try {
      const result = await api.resetPractice(scenario, by.trim())
      setNote(result.restored.length ? 'The borrow data is back as it came.' : 'Nothing to put back: the borrow data is already as it came.')
      setCanRun(result.restored.length > 0)
      onDone()
    } catch (e) {
      setNote(plainMessage(e))
    } finally {
      setBusy(false)
      setAsking(false)
    }
  }
  const runAgain = async () => {
    setBusy(true)
    try {
      await runPracticeDay(scenario)
      setNote('Done. What happened shows what the checks say now.')
      setCanRun(false)
    } catch (e) {
      setNote(plainMessage(e))
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="reset-practice">
      {!asking && <Button small icon="refresh" onClick={() => { setBy(lastName()); setAsking(true); setNote(null); setCanRun(false) }}>Reset the practice morning</Button>}
      {asking && (
        <span className="row">
          <span className="small">Put the borrow data back as it came? Your runs and decisions stay.</span>
          <input className="input reset-by" autoComplete="off" value={by} placeholder="Your name" aria-label="Your name" onChange={(e) => setBy(e.target.value)} />
          <Button small variant="primary" busy={busy} onClick={() => void reset()}>Yes, reset</Button>
          <Button small onClick={() => setAsking(false)}>Cancel</Button>
        </span>
      )}
      <span className="small muted" role="status">{note}</span>
      {canRun && <Button small variant="primary" busy={busy} onClick={() => void runAgain()}>Run the practice day again</Button>}
    </div>
  )
}
