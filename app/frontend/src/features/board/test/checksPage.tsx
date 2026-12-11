import { fireEvent } from '@testing-library/react'
import { aMeta } from '../../../test/meta'
import { aMorning } from '../../../test/morning'
import type { Answers } from '../../../test/sent'
import { aBoard, anOverview } from './answers'
import { board, openMarket } from './boardPage'
import { aMatrix } from './matrix'

/** Today over a fake server that answers the board and the morning of the practice day, and the overview with the checks table a test gives. */
export const checks = (answers: Answers, matrix = aMatrix()) => board(anOverview({ matrix }), answers)

export const withBoard = (board_ = aBoard(), morning = aMorning()) => ({
  'GET /api/board': { json: board_ },
  'GET /api/morning': { json: morning },
  'GET /api/meta': { json: aMeta() },
  'GET /api/version': { json: { version: 'v1' } },
})

/** A check's result opened as a person opens it: the market whose region the check is in is pressed, and then the check in the panel it opens. */
export async function openCell(market: string, name: RegExp) {
  const panel = await openMarket(market)
  fireEvent.click(panel.getByRole('button', { name }))
}
