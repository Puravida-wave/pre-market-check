import { fireEvent, screen, waitFor } from '@testing-library/react'
import { expect } from 'vitest'
import { aMorning } from '../../../test/morning'
import { openApp } from '../../../test/open'
import { dialogNamed } from '../../../test/parts'
import type { Answers } from '../../../test/sent'
import type { Overview } from '../types'
import { aBoard, anOverview } from './answers'

/** Today over a fake server that answers the overview, the board and the morning of the practice day, with what a test changes laid over them. */
export const board = (overview: Overview = anOverview(), answers?: Answers, search?: string) => openApp({
  hash: '/today',
  search,
  answers: { 'GET /api/overview': { json: overview }, 'GET /api/board': { json: aBoard() }, 'GET /api/morning': { json: aMorning() }, ...answers },
})

/** How long a screen has to draw after the server has answered: the first test of a file also waits for the screen's own code to be fetched. */
const DRAWN_WITHIN_MS = 4000

/** Today is drawn once the server's sentence is: the title stands while the day is read. */
export const drawn = () => waitFor(() => expect(document.querySelector('[data-first-answer]')).not.toBeNull(), { timeout: DRAWN_WITHIN_MS })

/** The markets are drawn once the overview is read too: the sentence comes with the board, the table with the overview. */
export const marketsDrawn = () => screen.findByRole('region', { name: 'Markets' }, { timeout: DRAWN_WITHIN_MS })

/** A market of the table, pressed: its panel on the right, once it has opened. */
export async function openMarket(name: string) {
  fireEvent.click(await screen.findByRole('button', { name }, { timeout: DRAWN_WITHIN_MS }))
  return dialogNamed(name)
}
