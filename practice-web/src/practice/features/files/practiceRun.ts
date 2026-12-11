import { useState } from 'react'
import { api } from '../../../shared/api'
import { plainMessage } from '../../../shared/api/errors'
import { createStore, useStore } from '../../../shared/hooks/store'
import { reloadRun } from '../../state/live'

// Running the checks on a day, from a button. One run at a time for a day, and every screen knows when one is going: a run reads the
// files, so nothing may be changed while it does, and a second press must not start a second run.

const busy = createStore<Record<string, boolean>>({})

/** A run of the checks is going on this day, started from a button of this app. */
const usePracticeBusy = (day: string): boolean => useStore(busy, (s) => Boolean(s[day]))

/**
 * Runs the checks on a day, as a Run button does, then waits until the screens hold the new run.
 * Asked again while a run is going, it does nothing: the run that is going is the one that counts.
 */
export async function runPracticeDay(day: string, at?: string): Promise<void> {
  if (busy.get()[day]) return
  busy.patch({ [day]: true })
  try {
    await api.runEngine(day, at)
    await reloadRun(day)
  } finally {
    busy.patch({ [day]: false })
  }
}

/** The one wrapper every "run the checks" button uses: the shared busy state, and the plain message when it fails. */
export function useRunChecks(day: string) {
  const running = usePracticeBusy(day)
  const [error, setError] = useState<string | null>(null)
  const run = async () => {
    setError(null)
    try {
      await runPracticeDay(day)
    } catch (e) {
      setError(plainMessage(e))
    }
  }
  return { running, error, run }
}
