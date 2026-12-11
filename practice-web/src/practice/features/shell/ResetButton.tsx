import { useEffect, useState } from 'react'
import { api } from '../../../shared/api'
import { plainMessage } from '../../../shared/api/errors'
import { Icon } from '../../../shared/ui/Icon'
import { validateApprover } from '../../../shared/lib/validation'
import { listenReset } from '../../state/live'
import { lastName, useName } from '../../state/name'
import { NameField } from '../../../shared/components/FormParts'
import { forgetNotes } from '../chapter/forms/NoteForm'
import { forgetSince } from '../chapter/since'

/** How long the second press is waited for. */
const ASK_MS = 12000

/** The second press counts from this long after the first, so the two clicks of a double click are one press. */
const ARM_MS = 1000

/** How long the server is given to say what a reset removes, before the second press counts without it. */
const PREVIEW_MS = 3000

const after = (ms: number): Promise<void> => new Promise((done) => window.setTimeout(done, ms))

/** The page after a reset: nothing an exercise kept in this browser stands, and the app opens at Set up. */
function startAgain(): void {
  forgetSince()
  forgetNotes()
  window.location.hash = '#/0/1'
  window.location.reload()
}

interface Preview {
  replaces: string[]
  removes: string[]
  /** The record of calls, blocks and decisions so far, which goes with the runs. */
  record?: string[]
}

/** What the reset will do, in one sentence, from what the server found. */
function words(preview: Preview | null): string {
  if (!preview) return 'It removes every run, answer, limit and decision.'
  const parts: string[] = []
  if (preview.replaces.length) parts.push(`puts back ${preview.replaces.join(', ')}`)
  if (preview.removes.length) parts.push(`removes ${preview.removes.join(', ')}`)
  const files = parts.length ? `It ${parts.join(' and ')}.` : 'Nothing has changed since the start, so it changes nothing.'
  // The record is what the guard's blocks are read from: it is named, because it goes too and the new one begins with who reset.
  return preview.record?.length ? `${files} The record of calls and blocks so far (${preview.record.join(', ')}) goes too: the new one begins with your name.` : files
}

/**
 * Start again: every run, answer, limit, decision and note is removed and the app opens at Set up. It asks twice and says what it will put back and
 * remove, because nothing brings them back. It is done under a person's own name, which begins the new record: the name is asked for with the
 * sentence, and without one nothing is reset. The second press counts only once the server has said what a reset removes, and never within a second
 * of the first. The server refuses it while the agents are working. Every other open page of the app hears of a reset from the server and starts
 * again with this one.
 */
export function ResetButton() {
  const [asking, setAsking] = useState(false)
  const [armed, setArmed] = useState(false)
  const [busy, setBusy] = useState(false)
  const [preview, setPreview] = useState<Preview | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [by, setBy] = useName()
  const [unnamed, setUnnamed] = useState(false)
  const nameProblem = validateApprover(by)
  // The second press is waited for from the first press, and again from every letter of the name.
  useEffect(() => {
    if (!asking) return
    const timer = window.setTimeout(() => setAsking(false), ASK_MS)
    return () => window.clearTimeout(timer)
  }, [asking, by])
  // A reset pressed on another page of the app reaches this one from the server: it starts again too.
  useEffect(() => listenReset(startAgain), [])
  const press = async () => {
    // While the server works on the reset nothing is asked of it again, from the button or from the name field.
    if (busy) return
    setError(null)
    if (!asking) {
      setAsking(true)
      setArmed(false)
      setUnnamed(false)
      // The name starts as the last one typed anywhere in the app, also one typed since the bar was drawn.
      setBy(lastName())
      setPreview(null)
      const said = api.resetPreview().then(setPreview, () => setPreview(null))
      void Promise.all([after(ARM_MS), Promise.race([said, after(PREVIEW_MS)])]).then(() => setArmed(true))
      return
    }
    if (!armed) return
    if (nameProblem) {
      setUnnamed(true)
      return
    }
    setBusy(true)
    try {
      await api.resetWorkshop(by.trim())
      startAgain()
    } catch (e) {
      setError(plainMessage(e))
      setBusy(false)
      setAsking(false)
    }
  }
  return (
    <div className="reset">
      <button type="button" className="btn btn-ghost btn-sm" data-asking={(asking && armed) || undefined} disabled={busy} onClick={() => void press()}>
        <Icon name="refresh" />{busy ? 'Resetting' : asking && armed ? 'Press again to reset' : 'Reset'}
      </button>
      {(asking || error) && (
        <div className="reset-note">
          <p role="status">{error ?? (armed ? words(preview) : 'Reading what a reset removes.')}</p>
          {asking && (
            <form onSubmit={(e) => { e.preventDefault(); void press() }}>
              <NameField value={by} onChange={setBy} invalid={unnamed && nameProblem !== null} />
              <p className="hint">The reset is recorded under your name.</p>
              {unnamed && nameProblem && <p className="error-text" role="alert">{nameProblem}</p>}
            </form>
          )}
        </div>
      )}
    </div>
  )
}
