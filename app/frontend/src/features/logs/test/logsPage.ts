import { fireEvent, screen, within } from '@testing-library/react'
import type { LogRow, Logs } from '../../../api/logs'
import { aLogs } from '../../../test/logRows'
import { aRunPipeline } from '../../../test/runSteps'
import { openApp } from '../../../test/open'
import { aHistory } from './answers'

/** The main area of the page, which is where a screen is drawn. */
export const main = () => within(screen.getByRole('main'))

type Answers = NonNullable<Parameters<typeof openApp>[0]>['answers']
interface Options {
  /** What of the answer of GET /logs a test changes besides the timeline. */
  logs?: Partial<Logs>
  /** Answers that take the place of the fixtures' own, or that the fixtures do not give. */
  answers?: Answers
  search?: string
}

/**
 * The Logs screen, opened on a day whose timeline is these rows, over a server that answers the log, the pipeline (nothing works) and the history as
 * the fixtures have them, unless a test changes one. It waits for the table of the log.
 */
export async function showing(timeline: LogRow[], { logs, answers, search }: Options = {}) {
  const page = openApp({
    hash: '/logs',
    search,
    answers: {
      'GET /api/logs': { json: aLogs({ timeline, ...logs }) },
      'GET /api/pipeline': { json: aRunPipeline() },
      'GET /api/history': { json: aHistory() },
      ...answers,
    },
  })
  // The page first draws a starting-up frame, whose <main> is replaced by the desk's: wait on the whole page, not on the first <main>.
  await screen.findByRole('region', { name: 'The log' })
  return page
}

/** The table card of the screen. */
export const log = () => within(main().getByRole('region', { name: 'The log' }))

/** The rows of the table, header left out. */
export const tableRows = () => log().queryAllByRole('row').slice(1)

/** What the "What happened" button of each row of the table says, in the order the table has them. */
export const sentences = () => tableRows().map((one) => within(one).getByRole('button').textContent)

/** The row of the table whose sentence this is, to read its cells in. */
export const rowOf = (sentence: string) => {
  const found = log().getByRole('button', { name: sentence }).closest('tr')
  if (found === null) throw new Error(`No row of the table says "${sentence}".`)
  return within(found)
}

/** The panel on the right. */
export const panel = () => within(main().getByRole('complementary', { name: 'The selected row' }))

/** What the panel says for each of its fields, as the label and the words beside it, in the order the panel has them. */
export const panelFields = () => ({
  labels: panel().getAllByRole('term').map((term) => term.textContent),
  words: panel().getAllByRole('definition').map((definition) => definition.textContent),
})

/** Press the row of the table whose sentence this is, as a person clicks it. */
export const pick = (sentence: string) => fireEvent.click(log().getByRole('button', { name: sentence }))
