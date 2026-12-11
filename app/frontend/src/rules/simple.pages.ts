import { fireEvent, waitFor } from '@testing-library/react'
import { isShown, rowsOf } from './simple.count'

const NEXT = /^Next (\d+)$/

/** A line "Next 25" and what pressing it did to the rows above it. */
export interface NextPage {
  /** The number the line says. */
  claimed: number
  /** The rows are a table's or a list's (`table`, `ul`, `ol`), not a list of cards. */
  table: boolean
  before: number
  after: number
  /** The first row after the press is not the one before it: the line showed the next rows, not the same ones. */
  moved: boolean
}

/** How long a press of Next 25 is given to show other rows: a server answers in a moment, and a screen that never changes is not waited for longer. */
const SERVER_TURNS_THE_PAGE_MS = 2000

const PAGER_BUTTON = /^(?:Next|First) \d+$/

const wordsOf = (element: Element | undefined): string => (element?.textContent ?? '').trim()

/** The elements that hold a screen's lines of pages ("First 25", "Next 25"), in the order of the page. */
function pagersIn(owner: Element): Element[] {
  const holders = [...owner.querySelectorAll('button')].filter((button) => PAGER_BUTTON.test(wordsOf(button))).map((button) => button.parentElement)
  return [...new Set(holders)].filter((holder) => holder !== null)
}

/** The list a line of pages stands under: the table, the list or the cards just above the line, a panel that is shut (it holds what a row opens) aside. */
function listAbove(pager: Element | undefined): Element | undefined {
  for (let at = pager?.previousElementSibling; at !== null && at !== undefined; at = at.previousElementSibling) {
    if (isShown(at, at.parentElement ?? at)) return at
  }
  return undefined
}

/** The rows a line of pages stands under. */
const rowsAbove = (pager: Element | undefined): Element[] => {
  const list = listAbove(pager)
  return list === undefined ? [] : rowsOf(list)
}

/**
 * Waits for the rows above a line of pages to be other rows than `first`. A part that is turned at once shows them by the time the press returns; one the
 * server turns draws itself again, its line of pages a new element, so the line is found again by its place among the lines of its part, once it is
 * drawn. A page that never changes is given `within` milliseconds and then read as it stands.
 */
async function untilOtherRows(owner: Element, at: number, first: string, within: number): Promise<void> {
  const changed = (): void => {
    const pager = pagersIn(owner)[at]
    if (pager === undefined) throw new Error('The part is being read: its line of pages is not drawn.')
    if (wordsOf(rowsAbove(pager)[0]) === first) throw new Error('The rows are the same.')
  }
  await waitFor(changed, { timeout: within }).catch(() => undefined)
}

async function press(line: Element, within: number): Promise<NextPage> {
  const owner = line.closest('section, main')
  const pager = line.parentElement
  const at = owner === null || pager === null ? -1 : pagersIn(owner).indexOf(pager)
  const before = rowsAbove(pager ?? undefined)
  const list = listAbove(pager ?? undefined)
  const first = wordsOf(before[0])
  fireEvent.click(line)
  if (owner !== null && at >= 0) await untilOtherRows(owner, at, first, within)
  const after = rowsAbove(owner === null ? undefined : pagersIn(owner)[at])
  return {
    claimed: Number.parseInt(NEXT.exec(wordsOf(line))?.[1] ?? '', 10),
    table: list !== undefined && ['TABLE', 'UL', 'OL'].includes(list.tagName),
    before: before.length,
    after: after.length,
    moved: wordsOf(after[0]) !== first,
  }
}

/**
 * Press every "Next 25" of a screen, one after the other, and read the rows above it before and after. A press the server answers is waited for, up to
 * `within` milliseconds, so that a part that pages on the server is counted as the others are.
 */
export async function pressNext(body: Element, within = SERVER_TURNS_THE_PAGE_MS): Promise<NextPage[]> {
  const lines = [...body.querySelectorAll('button')].filter((button) => NEXT.test(wordsOf(button)))
  const pages: NextPage[] = []
  for (const line of lines) pages.push(await press(line, within))
  return pages
}
