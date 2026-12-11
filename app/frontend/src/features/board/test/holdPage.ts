import { fireEvent, within } from '@testing-library/react'
import type { Person } from '../../../api/meta'
import { aMorning } from '../../../test/morning'
import { openApp } from '../../../test/open'
import { dialogNamed } from '../../../test/parts'
import { iAmThe, SAVES_WHO } from '../../../test/people'
import type { Answers } from '../../../test/sent'
import type { Board } from '../types'
import { aBoard, anOverview } from './answers'
import { openMarket } from './boardPage'

export const BOARD_DECISION = 'POST /api/board/decision'

/** The Board, as this person at the page (or as nobody), over a server that takes the decision on a market and answers the board it leaves. */
export async function asPerson(person: Person | null, answers?: Answers, board: Board = aBoard()) {
  const page = openApp({
    hash: '/today',
    answers: {
      ...SAVES_WHO,
      'GET /api/overview': { json: anOverview() },
      'GET /api/board': { json: board },
      'GET /api/morning': { json: aMorning() },
      [BOARD_DECISION]: { json: board },
      ...answers,
    },
  })
  if (person !== null) await iAmThe(person)
  return page
}

/** The result of the EU alerts, opened from London's panel, which its blocker stands in. */
export async function londonsResult() {
  fireEvent.click((await openMarket('London')).getByRole('button', { name: /XLON_MD_Primary, Critical/ }))
  return dialogNamed('Admiral alerts · EU')
}

/** The result of the US alerts, opened from New York's panel, which its blocker stands in. */
export async function newYorksResult() {
  fireEvent.click((await openMarket('New York')).getByRole('button', { name: /ENG-003, Critical/ }))
  return dialogNamed('Admiral alerts · US')
}

/** The Hold and Trade buttons of London in its panel, as this person at the page. */
export async function londonsPanelChoice(person: Person | null, answers?: Answers) {
  const page = await asPerson(person, answers)
  const choice = within((await openMarket('London')).getByRole('group', { name: 'Hold or trade London' }))
  return { page, hold: choice.getByRole('button', { name: 'Hold London' }), trade: choice.getByRole('button', { name: 'Trade London' }), choice }
}

/** The Hold and Trade buttons of London, from that result. */
export async function londonsChoice(person: Person | null, answers?: Answers) {
  const page = await asPerson(person, answers)
  const choice = within((await londonsResult()).getByRole('group', { name: 'Hold or trade London' }))
  return { page, hold: choice.getByRole('button', { name: 'Hold London' }), trade: choice.getByRole('button', { name: 'Trade London' }), choice }
}

/** Is this the card's main button: the shared Button drawn as the primary one. */
export const isMain = (button: HTMLElement): boolean => button.classList.contains('btn-primary')
