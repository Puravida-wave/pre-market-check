import { formatUtc } from '@shared/lib/format'
import type { Process, ProcessState } from '../api/processes'

/** Where a process stands, in one word. The colour of the word says it too, but the word is what is read. */
export const STATE_WORD: Record<ProcessState, string> = { running: 'Running', done: 'Done', failed: 'Failed', stopped: 'Stopped' }

/** Where a step of a process stands, in one word. */
export const STEP_WORD: Record<NonNullable<Process['steps']>[number]['state'], string> = {
  done: 'Done',
  running: 'Running',
  waiting: 'Waiting',
  failed: 'Failed',
}

/** Who started a process: the name it was started under. The saved run takes no name, and says so. */
export const byWords = (by: string | null): string => by ?? 'no name taken'

/** The seconds the server counted, as it counted them. */
export const secondsWords = (seconds: number): string => `${seconds} s`

/** When a process began, and, once it has ended, when. */
export const startedWords = (process: Pick<Process, 'started_at'>): string => `started ${formatUtc(process.started_at)}`
export const endedWords = (process: Pick<Process, 'ended_at'>): string => (process.ended_at === null ? 'Not ended yet' : formatUtc(process.ended_at))

/** The line under a process's title: who, when it started and the seconds. */
export const metaWords = (process: Process): string => `${byWords(process.by)} · ${startedWords(process)} · ${secondsWords(process.seconds)}`
