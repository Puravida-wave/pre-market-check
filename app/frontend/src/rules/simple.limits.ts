import type { Room } from '../app/screens'
import { sentencesIn } from './simple.count'
import type { Seen } from './simple.seen'

// docs/dashboard/contract.md, "What the page leaves out". Each number is held here, beside the sentence that gives it. The file mirrors the contract.
export const MOST = {
  deskTabs: 3,        // 1. "Desk tabs and an Engine room, no menus. The bar has three desk tabs and one button to the Engine room..."
  engineTabs: 5,      // 1. "...or, in the Engine room, five tabs and one button back to the desk, and nothing that opens a menu."
  roomButtons: 1,     // 1. The one plain button that switches the row of tabs.
  titles: 1,          // 2. "Every screen starts with its title..."
  sentences: 1,       // 2. "Every screen starts with its title and one sentence that answers its question, before any card."
  rows: 25,           // 4. "A table shows at most 25 rows, then Next 25."
  mainButtons: 1,     // 5. "A card has one main button..."
  otherButtons: 2,    // 5. "...and at most two others."
  words: 300,         // 6. "The middle column of a screen shows at most 300 words of sentences when it opens, on a morning with drafts to decide."
  middleCards: 6,     // 7. "The middle column of a screen has at most six cards..."
  rightCards: 4,      // 7. "...and the right column at most four."
}

/** One limit of the doc, held on one screen at one moment. `found` says what breaks it, or nothing when it holds. */
export interface Limit {
  /** The number of the limit in docs/dashboard/contract.md. */
  number: number
  sentence: string
  found: (seen: Seen) => string | undefined
}

const when = (broken: boolean, what: string): string | undefined => (broken ? what : undefined)
const listed = (what: string, found: string[]): string | undefined => when(found.length > 0, `${what}: ${found.join(', ')}`)

/** The words of the one button that switches the row of tabs: it says the row it leads to. */
const ROOM_BUTTON: Record<Room, string> = { desk: 'Engine room', engine: 'Desk' }

/** The bar shows the row of tabs of the screen on view: the desk's three and the button to the Engine room, or the Engine room's five and the Desk. */
function barHasItsRow(seen: Seen): string | undefined {
  const { tabs, roomButtons } = seen.opened
  const most = seen.room === 'desk' ? MOST.deskTabs : MOST.engineTabs
  const button = ROOM_BUTTON[seen.room]
  if (tabs !== most) return `${tabs} tabs on a screen of the ${seen.room === 'desk' ? 'desk' : 'Engine room'}, which has ${most}`
  const wrong = roomButtons.length !== MOST.roomButtons || roomButtons[0] !== button
  return wrong ? `buttons to the other row: ${roomButtons.join(', ') || 'none'}; wanted ${button}` : undefined
}
const noMenuInTheBar = (seen: Seen): string | undefined => listed('the bar opens something', seen.opened.barMenus)

function answerIsFirst(seen: Seen): string | undefined {
  const { titles, answer, said, answerFollowsTitle } = seen.opened
  if (titles !== MOST.titles) return `${titles} titles`
  if (answer === '') return `the screen has no first answer (data-first-answer); it says "${said}"`
  return when(!answerFollowsTitle, 'the element after the title is not the first answer (data-first-answer)')
}

/** The words of a text and nothing else: a run of blanks, a line break between two sentences, is no word. */
const wordsOf = (text: string): string => text.replace(/\s+/g, ' ').trim()

/** When the server refused, the first thing the screen says is its message, whole and with nothing added: its sentences are not counted. */
function answerIsTheMessage(answer: string, message: string): string | undefined {
  if (wordsOf(answer) === wordsOf(message)) return undefined
  return `the server said "${message}" and the screen starts with "${answer}"`
}

/** An empty answer is the other limit's: a screen with no first answer is found there. */
function answerIsOneSentence(seen: Seen): string | undefined {
  const { answer } = seen.opened
  if (answer === '') return undefined
  if (seen.refused !== null) return answerIsTheMessage(answer, seen.refused)
  const count = sentencesIn(answer)
  return when(count !== MOST.sentences, `${count} sentences: "${answer.slice(0, 60)}"`)
}

function aTableIsLong(seen: Seen): string | undefined {
  const long = seen.opened.lists.find((list) => list.rows > MOST.rows)
  return long ? `${long.label} shows ${long.rows} rows` : undefined
}

/** "Next 25" stands under a full page: it says the rows of a page, a table's page is 25, and pressing it shows the next rows, no more than it says. */
function aNextLineIsWrong(seen: Seen): string | undefined {
  const wrong = seen.pages.find((page) => page.before !== page.claimed || (page.table && page.claimed !== MOST.rows)
    || page.after < 1 || page.after > page.claimed || !page.moved)
  if (wrong === undefined) return undefined
  return `"Next ${wrong.claimed}" follows ${wrong.before} rows and shows ${wrong.after}${wrong.moved ? '' : ', the same first row'}`
}

function aCardHasTooManyButtons(seen: Seen): string | undefined {
  const card = seen.opened.cards.find((one) => one.main > MOST.mainButtons || one.others > MOST.otherButtons)
  return card ? `${card.label} shows ${card.main} main buttons and ${card.others} others` : undefined
}

/** Counted on a morning with drafts to decide, as the contract says; on another morning the limit is not asked. */
const tooManyWords = (seen: Seen): string | undefined => when(seen.draftsWait && seen.opened.words > MOST.words, `${seen.opened.words} words`)

function tooManyCards(seen: Seen): string | undefined {
  const { middleCards, rightCards } = seen.opened
  return when(middleCards > MOST.middleCards || rightCards > MOST.rightCards, `${middleCards} cards in the middle column, ${rightCards} in the right`)
}

const noDropdown = (seen: Seen): string | undefined => listed('the page opens something', seen.opened.dropdowns)

const FIRST_THING = `The first thing a screen says is ${MOST.sentences} sentence, or, when the server refused, the server's message word for word.`

export const LIMITS: Limit[] = [
  {
    number: 1,
    sentence: `The bar has ${MOST.deskTabs} desk tabs and an Engine room button, or in the Engine room ${MOST.engineTabs} tabs and a Desk button.`,
    found: barHasItsRow,
  },
  { number: 1, sentence: 'Nothing in the bar opens a menu.', found: noMenuInTheBar },
  { number: 2, sentence: 'A screen has one title, and the first thing after it is its answer, before any card.', found: answerIsFirst },
  { number: 2, sentence: FIRST_THING, found: answerIsOneSentence },
  { number: 4, sentence: `A table or a list shows at most ${MOST.rows} rows.`, found: aTableIsLong },
  { number: 4, sentence: `A line "Next ${MOST.rows}" stands under a full page and shows the next rows.`, found: aNextLineIsWrong },
  { number: 5, sentence: `A card has at most ${MOST.mainButtons} main button and at most ${MOST.otherButtons} others.`, found: aCardHasTooManyButtons },
  { number: 6, sentence: `The middle column shows at most ${MOST.words} words when it opens, on a morning with drafts to decide, a table's cells not counted.`,
    found: tooManyWords },
  { number: 7, sentence: `The middle column has at most ${MOST.middleCards} cards, and the right column at most ${MOST.rightCards}.`, found: tooManyCards },
  { number: 10, sentence: 'Nothing on the page is a select, a menu or a disclosure triangle.', found: noDropdown },
]
