import type { StepStatus } from '../../api/pipeline'
import type { Process } from '../../api/processes'
import { STATUS_WORD } from '../../lib/stepWords'

/**
 * Where a step stands, in the words of the Run steps panel: the desk's words for a status, except that a step that waits says only "Waiting", because
 * what it waits for is the server's own words after the dot ("Waiting · 2 drafts wait for a person"). The page never guesses the rest.
 */
export const STANDS: Record<StepStatus, string> = { ...STATUS_WORD, waiting: 'Waiting' }

/**
 * The look of a step of a process that runs now (the checks' six, as GET /processes gives them): the same dot and colour as the record's step that
 * stands in the same place. The word beside it is the process's own (`STEP_WORD`), never the record's: a step that waits for its turn is not one that
 * waits for a person.
 */
export const LIVE_STATUS: Record<NonNullable<Process['steps']>[number]['state'], StepStatus> = {
  done: 'done',
  running: 'active',
  waiting: 'waiting',
  failed: 'failed',
}
