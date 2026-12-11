import {
  buttonCount, cardsOf, elementAfter, everyCard, isShown, nameOf, opensSomething, RIGHT_COLUMN, rowsOf, SCREEN_READER_ONLY, sentenceWords, TABLE_CELL,
} from './simple.count'

/** One list or table of a screen, with the rows it shows. */
export interface ListReading {
  label: string
  rows: number
}

/** One card of a screen, with its own buttons: the main one and the others. */
export interface CardReading {
  label: string
  main: number
  others: number
}

/** What the limits count on the page as a screen opens: the bar, and the screen's body, the `main` element. */
export interface Reading {
  /** The tabs of the bar: the links of its navigation. */
  tabs: number
  /** The words of each plain button of the bar that switches the row of tabs: "Engine room" on a desk screen, "Desk" in the Engine room. */
  roomButtons: string[]
  /** What in the bar opens a menu, a list to pick from or a fold. */
  barMenus: string[]
  titles: number
  /** The first answer: the words of the element marked `data-first-answer`. */
  answer: string
  /** What the screen says first, when it has no first answer: the start of its words. */
  said: string
  answerFollowsTitle: boolean
  lists: ListReading[]
  cards: CardReading[]
  /** The words of sentences the middle column shows: the screen's body but its right column, a table's cells and screen-reader text not counted. */
  words: number
  middleCards: number
  rightCards: number
  /** What anywhere on the page opens a menu, a list to pick from or a fold. */
  dropdowns: string[]
}

/** The first words a piece of the page says, one text and the next set apart by a blank. */
function firstWords(body: Element, most: number): string {
  const walker = body.ownerDocument.createTreeWalker(body, NodeFilter.SHOW_TEXT)
  const said: string[] = []
  for (let node = walker.nextNode(); node !== null && said.join(' ').length < most; node = walker.nextNode()) {
    said.push((node.textContent ?? '').trim())
  }
  return said.filter((text) => text !== '').join(' ').slice(0, most)
}

/** The lists and tables of a piece of the page, each with the rows it shows. */
export function listsIn(body: Element): ListReading[] {
  return [...body.querySelectorAll('ul, ol, table')].map((list) => ({ label: nameOf(list), rows: rowsOf(list).length }))
}

/** The bar: the page's own `header`, outside the screen and outside any dialog. */
function barOf(page: Document): Element | undefined {
  return [...page.querySelectorAll('header')].find((header) => header.closest('main, dialog') === null)
}

function theBar(page: Document): Pick<Reading, 'tabs' | 'roomButtons' | 'barMenus'> {
  const bar = barOf(page)
  if (bar === undefined) return { tabs: 0, roomButtons: [], barMenus: [] }
  const shown = (element: Element): boolean => isShown(element, bar)
  return {
    tabs: [...bar.querySelectorAll('nav a[href]')].filter(shown).length,
    roomButtons: [...bar.querySelectorAll('button[data-room]')].filter(shown).map((button) => (button.textContent ?? '').trim()),
    barMenus: opensSomething(bar),
  }
}

function theHead(page: Document, body: Element): Pick<Reading, 'titles' | 'answer' | 'said' | 'answerFollowsTitle'> {
  const titles = [...page.querySelectorAll('h1')].filter((title) => isShown(title, page.body))
  const first = titles[0]
  return {
    titles: titles.length,
    answer: (page.querySelector('[data-first-answer]')?.textContent ?? '').trim(),
    said: firstWords(body, 100),
    answerFollowsTitle: titles.length === 1 && first !== undefined && elementAfter(first)?.hasAttribute('data-first-answer') === true,
  }
}

/** The middle column is the screen's body but its right column. Its words leave out a table's cells and what only a screen reader says. */
function theColumns(body: Element): Pick<Reading, 'words' | 'middleCards' | 'rightCards'> {
  const right = [...body.querySelectorAll(RIGHT_COLUMN)].flatMap((column) => cardsOf(column))
  const words = sentenceWords(body, `${RIGHT_COLUMN}, ${TABLE_CELL}, ${SCREEN_READER_ONLY}`)
  return { words, middleCards: cardsOf(body, RIGHT_COLUMN).length, rightCards: right.length }
}

/** Read the page as it stands: the bar, the title anywhere, everything else in the screen's body, the `main` element. */
export function measure(page: Document): Reading {
  const body = page.querySelector('main')
  if (body === null) throw new Error('The page has no main element: there is no screen to count.')
  const cards = everyCard(body).map((card) => ({ label: nameOf(card), ...buttonCount(card) }))
  return { ...theBar(page), ...theHead(page, body), lists: listsIn(body), cards, ...theColumns(body), dropdowns: opensSomething(page.body) }
}
