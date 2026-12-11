// How a test of the contract reads the page: by its words, as a person does, and never by a class or a test id.
import { fireEvent, screen, waitFor } from '@testing-library/react'
import { expect } from 'vitest'
import { answer } from './theirs'

/** More presses than any table has pages: a screen whose Next never ends is a failure, not a loop. */
const MOST_PRESSES = 400

/** A text with every run of blanks as one blank, so a line break in the server's text and one on the page compare equal. */
export const plain = (text: string): string => text.replace(/\s+/g, ' ').trim()

/** Every word the page shows now, the bar and any open dialog included. */
export const pageWords = (): string => plain(document.body.textContent ?? '')

/** The one sentence a screen starts with, or '' while it has none. */
export const firstAnswer = (): string => plain(answer())

/** What the screen itself says now, without the bar: the first words of the main area. */
const screenWords = (): string => plain(document.querySelector('main')?.textContent ?? '').slice(0, 400)

/**
 * `waitFor` looks again whenever the page changes. A look that turns the pages of a table changes the page itself, so it would call itself again before
 * any timer could run, and a text that never comes would never time out. These waits look only at an interval instead: nothing in the page is watched.
 */
const LOOK_AT_AN_INTERVAL = { attributes: true, attributeFilter: ['data-nothing-sets-this'] }

/** Wait for what a test expects. When it never comes, the failure is the reason alone and not the whole page written out. */
export const until = (check: () => void): Promise<void> => waitFor(check, { onTimeout: (error) => error, mutationObserverOptions: LOOK_AT_AN_INTERVAL })

/** Wait until the screen has read its data and says its first sentence. A screen that never does fails with what it says in its place. */
export async function untilRead(): Promise<string> {
  await waitFor(() => expect(firstAnswer()).not.toBe(''), { onTimeout: () => new Error(`The screen never said its first sentence. It says: ${screenWords()}`) })
  return firstAnswer()
}

const NEXT_PAGE = /^Next \d+$/
const FIRST_PAGE = /^First \d+$/

/**
 * The parts whose pages the server turns, by their heading: a press of their Next 25 reads the next page from the server, so nothing on the screen
 * changes at once. A look that turns the pages of the tables leaves them alone; their own tests turn them.
 */
const TURNED_BY_THE_SERVER = ['History']

const turnedByTheServer = (button: HTMLElement): boolean => TURNED_BY_THE_SERVER.includes(button.closest('section')?.querySelector('h2')?.textContent ?? '')

/** The button of a table's pager that says this, in the main area, or undefined when there is none. */
const pagerButton = (words: RegExp): HTMLElement | undefined => (
  [...screen.getByRole('main').querySelectorAll<HTMLElement>('button')]
    .find((button) => words.test(plain(button.textContent ?? '')) && !turnedByTheServer(button))
)

/**
 * What a look sees on every page of the screen's tables, the looks joined by a blank. A table shows at most 25 rows and then **Next 25** (contract,
 * "Tables in pages"), so a row on a later page is shown: it is a press away and nothing is folded. This starts on the first page, turns each page once,
 * and goes back to the first, so a second look sees what the first saw. A press that does not turn the page is an error, never a loop.
 */
export function onEveryPage(look: () => string): string {
  const first = pagerButton(FIRST_PAGE)
  if (first !== undefined) fireEvent.click(first)
  let words = pageWords()
  const seen = [look()]
  for (let presses = 0; presses < MOST_PRESSES; presses += 1) {
    const next = pagerButton(NEXT_PAGE)
    if (next === undefined) break
    fireEvent.click(next)
    const turned = pageWords()
    if (turned === words) throw new Error(`Pressing "${plain(next.textContent ?? '')}" turned no page.`)
    seen.push(look())
    words = turned
  }
  const back = pagerButton(FIRST_PAGE)
  if (back !== undefined) fireEvent.click(back)
  return seen.join(' ')
}

/** Every word the screen shows across all the pages of its tables. */
export const wordsOfEveryPage = (): string => onEveryPage(pageWords)

/**
 * The texts the page does not show, among the ones it should: each as it was sent, compared with every run of blanks as one. A text on any page of a
 * table of 25 rows a page is shown.
 */
export function notShown(texts: readonly string[]): string[] {
  const words = wordsOfEveryPage()
  return texts.filter((text) => !words.includes(plain(text)))
}
