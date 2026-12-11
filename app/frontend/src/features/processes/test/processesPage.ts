import { fireEvent, screen, within } from '@testing-library/react'
import type { Process, ProcessDetail } from '../../../api/processes'
import { openBar, strip } from '../../../app/layout/test/barPage'
import { aProcessDetail, aProcessList } from '../../../test/processes'

type Answers = NonNullable<Parameters<typeof openBar>[0]>

/** What the server answers for the processes: the list, and each process by its id when it is read for its output. */
export interface Serving {
  list: Process[]
  details?: ProcessDetail[]
}

/** The page on a screen that needs nothing of its own, with the processes the server lists. */
export async function openWith({ list, details = [] }: Serving, answers: Answers = {}) {
  const detailAnswers = Object.fromEntries(details.map((one) => [`GET /api/processes/${one.id}`, { json: one }]))
  return openBar({ 'GET /api/processes': { json: aProcessList(list) }, ...detailAnswers, ...answers })
}

/** The strip's own button for the processes: its name says how many run. */
export const stripButton = () => within(strip()).getByRole('button', { name: /^Processes/ })

/** The panel on the right: named by what it shows, "Processes" for the list and the process's own title for one. */
export const panel = (name = 'Processes') => within(screen.getByRole('dialog', { name }))

export async function openPanel(name = 'Processes') {
  fireEvent.click(stripButton())
  return within(await screen.findByRole('dialog', { name }))
}

export { aProcessDetail }
