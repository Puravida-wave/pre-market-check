// @vitest-environment node
import { describe, expect, it } from 'vitest'
import { LIMITS, MOST, type Limit } from './simple.limits'
import type { NextPage } from './simple.pages'
import type { Reading } from './simple.reading'
import type { Seen } from './simple.seen'

const OPENED: Reading = {
  tabs: 3, roomButtons: ['Engine room'], barMenus: [], titles: 1, answer: 'Two markets wait.', said: 'Today Two markets wait.', answerFollowsTitle: true,
  lists: [{ label: 'table', rows: 25 }], cards: [{ label: 'article', main: 1, others: 2 }], words: 300, middleCards: 6, rightCards: 4, dropdowns: [],
}
const PAGE: NextPage = { claimed: 25, table: true, before: 25, after: 3, moved: true }
/** A screen that keeps every limit, each at its most, and then the same screen with something changed. */
const CALM: Seen = { moment: 'to-decide', screen: 'today', room: 'desk', opened: OPENED, pages: [PAGE], draftsWait: true, refused: null }
const seen = (over: Partial<Seen>): Seen => ({ ...CALM, ...over })
const opened = (over: Partial<Reading>): Seen => seen({ opened: { ...OPENED, ...over } })
/** A screen of the Engine room: its five tabs and the button back to the desk, with what a test changes laid over them. */
const engine = (over: Partial<Reading> = {}): Seen => seen({ room: 'engine', screen: 'run', opened: { ...OPENED, tabs: 5, roomButtons: ['Desk'], ...over } })
const paged = (over: Partial<NextPage>): Seen => seen({ pages: [{ ...PAGE, ...over }] })

/** What the server said, as recorded, when it refused (two sentences, and the page shows both). */
const MESSAGE = 'There is no run for practice yet, so there is nothing for the board to show. Run the checks first.'
const FIRST_SENTENCE = 'There is no run for practice yet, so there is nothing for the board to show.'
/** A screen that opened on an answer the server refused with MESSAGE, and starts with `answer`. */
const refusedWith = (answer: string): Seen => seen({ refused: MESSAGE, opened: { ...OPENED, answer } })

function limitSaying(start: string): Limit {
  const found = LIMITS.find((limit) => limit.sentence.startsWith(start))
  if (found === undefined) throw new Error(`No limit starts with "${start}".`)
  return found
}

/** What each limit stops: one past each number, and each way a screen can say more or other than the contract lets it. */
const BROKEN: [string, string, Seen][] = [
  ['The bar has', 'two desk tabs', opened({ tabs: 2 })], ['The bar has', 'four desk tabs', opened({ tabs: 4 })],
  ['The bar has', 'no Engine room button on a desk screen', opened({ roomButtons: [] })],
  ['The bar has', 'the Desk button on a desk screen', opened({ roomButtons: ['Desk'] })],
  ['The bar has', 'two buttons to the other row', opened({ roomButtons: ['Engine room', 'Desk'] })],
  ['The bar has', 'four tabs in the Engine room', engine({ tabs: 4 })], ['The bar has', 'six tabs in the Engine room', engine({ tabs: 6 })],
  ['The bar has', 'the desk\'s three tabs in the Engine room', engine({ tabs: 3 })],
  ['The bar has', 'no Desk button in the Engine room', engine({ roomButtons: [] })],
  ['The bar has', 'the Engine room button in the Engine room', engine({ roomButtons: ['Engine room'] })],
  ['Nothing in the bar', 'a menu in the bar', opened({ barMenus: ['button "More"'] })],
  ['A screen has one title', 'two titles', opened({ titles: 2 })],
  ['A screen has one title', 'something else comes first', opened({ answerFollowsTitle: false })],
  ['A screen has one title', 'no first answer, only the words of an error', opened({ answer: '', said: 'The board did not load' })],
  ['The first thing', 'two sentences', opened({ answer: 'Wednesday 4 November 2026. Every check was read.' })],
  ['The first thing', 'the words of a refusal on a screen the server did not refuse: its two sentences', opened({ answer: MESSAGE })],
  ['The first thing', 'a sentence of the page itself where the server refused', refusedWith('The board has not run yet.')],
  ['The first thing', 'only the first sentence of what the server said', refusedWith(FIRST_SENTENCE)],
  ['The first thing', 'words added after what the server said', refusedWith(`${MESSAGE} Ask your lead.`)],
  ['The first thing', 'a sentence of the page before what the server said', refusedWith(`Nothing to show. ${MESSAGE}`)],
  ['The first thing', 'a word of what the server said changed', refusedWith(MESSAGE.replace('practice', 'today'))],
  ['The first thing', 'a word of what the server said dropped', refusedWith(MESSAGE.replace(' yet,', ''))],
  ['A table or a list', 'twenty-six rows', opened({ lists: [{ label: 'table', rows: 26 }] })],
  ['A line "Next', 'a line under a page that is not full', paged({ before: 24 })],
  ['A line "Next', 'a table that goes by 26', paged({ claimed: 26, before: 26 })],
  ['A line "Next', 'a press that shows more than the line says', paged({ after: 26 })],
  ['A line "Next', 'a press that shows nothing', paged({ after: 0 })],
  ['A line "Next', 'a press that shows the same rows', paged({ moved: false })],
  ['A card has', 'two main buttons', opened({ cards: [{ label: 'article', main: 2, others: 0 }] })],
  ['A card has', 'three other buttons', opened({ cards: [{ label: 'article', main: 1, others: 3 }] })],
  ['The middle column shows', '301 words on a morning with drafts to decide', opened({ words: 301 })],
  ['The middle column has', 'seven cards in the middle column', opened({ middleCards: 7 })],
  ['The middle column has', 'five cards in the right column', opened({ rightCards: 5 })],
  ['Nothing on the page', 'a select on the screen', opened({ dropdowns: ['select ""'] })],
]

/** What the limits let pass: the first answer as the server said it, a list of cards that goes by six, and words on a morning with nothing to decide. */
const KEPT: [string, string, Seen][] = [
  ['The bar has', 'the five tabs and the Desk button of the Engine room', engine()],
  ['The first thing', 'what the server said, whole, though it is two sentences', refusedWith(MESSAGE)],
  ['The first thing', 'what the server said with a line break between its sentences', refusedWith(MESSAGE.replace('. Run', '.\n   Run'))],
  ['The first thing', 'no first answer on a refused screen: the limit that wants one finds it', refusedWith('')],
  ['A line "Next', 'a list of cards that goes by six', paged({ table: false, claimed: 6, before: 6, after: 6 })],
  ['The middle column shows', '301 words on a morning with no draft to decide, which is not counted', seen({ ...opened({ words: 301 }), draftsWait: false })],
]

describe('the limits of what the page leaves out, each proved on a screen that keeps it and on ones that break it', () => {
  it('holds a screen at every most of the contract: it breaks no limit', () => {
    expect(LIMITS.map((limit) => limit.found(CALM))).toEqual(LIMITS.map(() => undefined))
  })

  it('holds the numbers of the contract, docs/dashboard/contract.md "What the page leaves out"', () => {
    expect(MOST).toEqual({
      deskTabs: 3, engineTabs: 5, roomButtons: 1, titles: 1, sentences: 1, rows: 25, mainButtons: 1, otherButtons: 2, words: 300, middleCards: 6, rightCards: 4,
    })
  })

  it('counts the limits the contract says a test counts: 1, 2, 4, 5, 6, 7 and 10', () => {
    expect([...new Set(LIMITS.map((limit) => limit.number))]).toEqual([1, 2, 4, 5, 6, 7, 10])
  })

  it.each(BROKEN)('%s: stops %s', (start, _what, screen) => {
    expect(limitSaying(start).found(screen)).toBeDefined()
  })

  it.each(KEPT)('%s: lets pass %s', (start, _what, screen) => {
    expect(limitSaying(start).found(screen)).toBeUndefined()
  })

  it('says what the server said and what the screen starts with, whole, when they differ', () => {
    const found = limitSaying('The first thing').found(refusedWith(`${MESSAGE} Ask your lead.`))
    expect(found).toBe(`the server said "${MESSAGE}" and the screen starts with "${MESSAGE} Ask your lead."`)
  })
})
