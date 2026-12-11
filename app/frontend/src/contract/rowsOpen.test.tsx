// Every row of every table on every screen opens something. A row is a button or a link a person can reach with the keyboard and press, stretched over
// the whole row (`dx-row-stretch`, or `dx-lg-pick` on Logs), so that the pointer and the keyboard both open it. What a row opens is what its table's
// `opens` says (components/RowDetail.tsx).
import { cleanup, waitFor } from '@testing-library/react'
import { expect } from 'vitest'
import { describe, it } from 'vitest'
import { expectFound, expectNone } from '@shared/rules/prove'
import { SCREEN_IDS } from '../rules/screens'
import { openOn, wholeMoments } from './test/real'

/** How long a screen has to say its first sentence after the server has answered. */
const FIRST_ANSWER_WITHIN_MS = 4000
/** What opening every screen at every moment may take, in milliseconds. */
const OPENING_MS = 300_000

/**
 * The rows of the data a person sees on the screen: the body of each table, in the page and in its right column. A table that is only a drawing (the bar of
 * a region's results) and a row that only names the group of the rows under it (a phase of the steps) hold no data of their own.
 */
const DATA_ROWS = 'main table:not([role="presentation"]) tbody tr:not(:has(> th[scope="colgroup"]))'
const rowsShown = (): HTMLTableRowElement[] => [...document.querySelectorAll<HTMLTableRowElement>(DATA_ROWS)]

/** The one control that opens a row, stretched over it: the shared one, and the one of a row of the log, which is the same stretched button. */
const OPENER = '.dx-row-stretch, .dx-lg-pick'

/** A part of a screen that is still being read says so in a line of its own (components/ReadingLine.tsx). */
const STILL_READING = 'main .dx-part-reading'

/** A screen has said what it will say and no part of it is still being read, or has said that it could not read: an alert ends the waiting. */
async function untilItSpeaks(): Promise<void> {
  const spoken = (): void => {
    const first = document.querySelector('[data-first-answer]')?.textContent ?? ''
    expect((first !== '' && document.querySelector(STILL_READING) === null) || document.querySelector('[role="alert"]') !== null).toBe(true)
  }
  await waitFor(spoken, { timeout: FIRST_ANSWER_WITHIN_MS }).catch(() => undefined)
}

/** Whether a row has the one control a person presses to open it: a button or a link, reachable by the keyboard, stretched over the row. */
const opens = (row: HTMLElement): boolean => {
  const openers = [...row.querySelectorAll<HTMLElement>(OPENER)]
  return openers.length === 1 && openers.every((opener) => opener.matches('button:not([disabled]), a[href]') && opener.tabIndex >= 0)
}

/** The card a row is in, by its name: its label or its heading, else its first words. */
const cardOf = (row: HTMLElement): string => {
  const card = row.closest('section, article, aside')
  const name = card?.getAttribute('aria-label') ?? card?.querySelector('h1, h2, h3')?.textContent ?? (card?.textContent ?? '').trim().slice(0, 30)
  return `card "${name}"`
}

/** The rows of a screen at a moment that open nothing, each named by its screen, its moment and its first words. */
async function rowsThatOpenNothing(moment: string, screen: string): Promise<string[]> {
  await openOn(moment, { hash: `/${screen}` })
  await untilItSpeaks()
  const rows = rowsShown()
  const named = (row: HTMLElement): string => `#/${screen} at ${moment}: ${cardOf(row)}, row "${(row.textContent ?? '').trim().slice(0, 40)}"`
  const closed = rows.filter((row) => !opens(row)).map(named)
  cleanup()
  return closed
}

describe('every table row, on every screen, at every recorded moment, opens something', { timeout: OPENING_MS }, () => {
  it('has screens and moments to look at', () => {
    expectFound('screen in the route table', SCREEN_IDS.length)
    expectFound('recorded moment that holds a whole page', wholeMoments().length)
  })

  it('finds a row to open on a morning with something to decide', async () => {
    await openOn('to-decide', { hash: '/today' })
    await untilItSpeaks()
    expectFound('row of a table', rowsShown().length)
    cleanup()
  })

  for (const screen of SCREEN_IDS) {
    it(`has no row that opens nothing on #/${screen}`, async () => {
      const closed: string[] = []
      for (const moment of wholeMoments()) closed.push(...await rowsThatOpenNothing(moment, screen))
      expectNone(closed)
    })
  }
})
