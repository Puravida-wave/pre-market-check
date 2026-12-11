import { api } from '../../../shared/api'
import type { TaskAction } from '../../chapters/content'
import { sessionStore } from '../../state/session'
import { reloadRun } from '../../state/live'
import { runPracticeDay } from '../files/practiceRun'
import { readHandoverNote } from './handoverRead'

/** Loads the saved practice run, when the live one failed or hit a rate limit, and reads the run again: what the number check and the path check say of it is in the run. */
export async function loadSavedRun(day: string): Promise<void> {
  await api.loadSavedRun(day)
  await reloadRun(day)
}

/** Reads the handover note that is on disk and keeps it for the page. It writes nothing, so a note Claude wrote shows as well as one the button wrote. */
export async function keepHandover(): Promise<void> {
  const note = await readHandoverNote()
  if (note) sessionStore.patch({ handover: note })
}

/** What a button does: ask the server for one thing, then keep what it answered, or read the run again. */
export async function perform(action: TaskAction, day: string): Promise<void> {
  switch (action.kind) {
    case 'engine':
      await runPracticeDay(day, action.at)
      return
    case 'recheck':
      await api.recheck(day, action.at)
      break
    case 'start':
      await api.startAgent(day)
      break
    case 'cite':
      await api.runCite(day)
      break
    case 'score':
      await api.score(day)
      break
    case 'path':
      await api.runPath(day)
      break
    case 'judge':
      await api.runJudge(day)
      break
    case 'handover':
      sessionStore.patch({ handover: await api.writeHandover() })
      return
    case 'ready':
      sessionStore.patch({ ready: await api.ready(true) })
      return
  }
  await reloadRun(day)
}
