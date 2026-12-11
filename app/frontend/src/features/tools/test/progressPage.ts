import { fireEvent, screen, within } from '@testing-library/react'
import { aProcess, aProcessDetail, aProcessList, aRunningProcess, checksSteps } from '../../../test/processes'
import { LATE_MS } from '../../../test/time'
import { aChecksRun } from './answers'
import { CHECKS, open, openDialog, typeName } from './toolsPage'

/** What the server says of the processes, as the test moves it along. */
export const serving = { list: aProcessList(), detail: aProcessDetail() }
const live = {
  'GET /api/processes': () => ({ json: serving.list }),
  'GET /api/processes/p9': () => ({ json: serving.detail }),
}

/** The checks, running: this many steps done, and the seconds it has run. */
export const running = (done: number, seconds: number) => aRunningProcess({
  id: 'p9', seconds, steps: checksSteps(done), sentence: `Step ${done + 1} of 6 is running: Read the data.`,
})

/** The checks, done: all six steps. */
export const finished = aProcess({
  id: 'p9', seconds: 6, steps: checksSteps(6).map((step) => ({ ...step, state: 'done' })), sentence: 'The checks ran, steps 1 to 6.',
})

export const card = () => within(screen.getByRole('region', { name: 'Nothing ran yet' }))
export const block = () => card().getByRole('status', { name: 'What the last tool said' })

/** Press Run the checks and say a name, with the server holding the answer back. */
export async function startChecks(answers: Parameters<typeof open>[0] = {}) {
  const page = open({ 'POST /api/checks': { json: aChecksRun({ process: 'p9' }), delayMs: LATE_MS }, ...live, ...answers })
  const dialog = await openDialog()
  typeName(dialog, 'Ana Ruiz')
  fireEvent.click(dialog.getByRole('button', { name: CHECKS }))
  return page
}
