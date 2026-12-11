// Counting what a person sees on a rendered screen. Each helper is small and pure: it reads a piece of the page and returns a number or a list.

const NEVER_SEEN = new Set(['script', 'style', 'template', 'noscript'])
/** The words inside these are not read as text: a choice list is one control, and a text box holds what the person types. */
const NOT_TEXT = new Set([...NEVER_SEEN, 'select', 'option', 'textarea'])
const HIDDEN_BY_STYLE = /display:\s*none|visibility:\s*hidden/

/** The words only a screen reader says: a person hears them, and the column does not show them. */
export const SCREEN_READER_ONLY = '.sr-only'
/** The cells of a table: their words are the table's, not the column's sentences. */
export const TABLE_CELL = 'td, th, [role="cell"], [role="gridcell"], [role="rowheader"], [role="columnheader"]'

/**
 * What opens a menu, a list to pick from or a fold: a select or a list of suggestions, a menu and its items, a popup, a combobox, a disclosure
 * triangle (`details`, or anything that says it is expanded or collapsed). None of them is anywhere on the page.
 */
export const OPENS_SOMETHING = [
  'select', 'datalist', 'input[list]', 'menu', 'details', 'summary',
  '[aria-haspopup]', '[aria-expanded]', '[role="menu"]', '[role="menubar"]', '[role="menuitem"]', '[role="listbox"]', '[role="combobox"]',
].join(', ')

/**
 * A card: an `article` (a region, a draft, an explanation, a market's item) or a headed part of a screen (`dx-part`, and Logs' own `dx-lg-card`). A
 * card inside a card belongs to that card, not to the column.
 */
export const CARD = 'article, .dx-part, .dx-lg-card'
/** A main button: the shared Button with `variant="primary"`. */
const MAIN = '.btn-primary'
/** What a person sees as a button: a button, anything that says it is one, and a link drawn as one. */
const BUTTON = 'button, [role="button"], a.btn'
/** A table's own buttons, in its rows and its line of pages, belong to the table, not to the card that holds it. */
const OF_A_TABLE = 'table, [role="table"], [role="grid"], .dx-pager'
/** The right column of a screen is its `aside`, beside the middle column: on Settings the job card, on Logs the row. */
export const RIGHT_COLUMN = 'aside'

/** What takes a piece of the page out of sight. `aria-hidden` and `sr-only` do not: a person still sees the one and hears the other. */
function hides(element: Element, from: Node | null): boolean {
  const tag = element.tagName.toLowerCase()
  if (NEVER_SEEN.has(tag) || element.hasAttribute('hidden') || HIDDEN_BY_STYLE.test(element.getAttribute('style') ?? '')) return true
  if (tag === 'dialog') return !element.hasAttribute('open')
  const closedDetails = tag === 'details' && !element.hasAttribute('open')
  return closedDetails && from !== null && !(from instanceof Element && from.tagName.toLowerCase() === 'summary')
}

/** Can a person see this, as the screen opens: nothing around it is hidden, in a closed `details` (but its summary), or in a dialog that is shut. */
export function isShown(node: Node, root: Element): boolean {
  let from: Node | null = node instanceof Element ? null : node
  for (let at: Element | null = node instanceof Element ? node : node.parentElement; at !== null; at = at.parentElement) {
    if (hides(at, from)) return false
    if (at === root) return true
    from = at
  }
  return true
}

const wordsIn = (text: string): number => text.split(/\s+/).filter((word) => /[\p{L}\p{N}]/u.test(word)).length

/** Is this element inside something of `apart`, below `root`: the words and the buttons there are not this piece's. */
const setApart = (element: Element | null, root: Element, apart: string | undefined): boolean => {
  const inside = apart === undefined ? null : element?.closest(apart)
  return inside !== null && inside !== undefined && root.contains(inside) && inside !== root
}

/** The elements that hold a block of text: what is written inside a paragraph, an item or a heading, its links and its bold too, is one block. */
const BLOCK = 'p, li, dd, dt, h1, h2, h3, h4, h5, h6, blockquote, figcaption, caption, legend, pre, div, section, article, aside, header, footer, main, ul, ol'
/** A sentence ends with a stop, a question mark or an exclamation mark, maybe inside a closing quote or bracket, then a blank or the end. */
const SENTENCE_END = /[.!?]["'\u201d\u2019)\]]?(?=\s|$)/u

/** The text of each block of a piece of the page that a person sees, left out what is inside `apart`. */
function blocksOf(root: Element, apart: string | undefined): string[] {
  const blocks = new Map<Element, string[]>()
  const walker = root.ownerDocument.createTreeWalker(root, NodeFilter.SHOW_TEXT)
  for (let node = walker.nextNode(); node !== null; node = walker.nextNode()) {
    const parent = node.parentElement
    const block = parent?.closest(BLOCK)
    if (parent && block && !NOT_TEXT.has(parent.tagName.toLowerCase()) && isShown(node, root) && !setApart(parent, root, apart)) {
      blocks.set(block, [...(blocks.get(block) ?? []), node.textContent ?? ''])
    }
  }
  return [...blocks.values()].map((texts) => texts.join(' ').replace(/\s+/g, ' ').trim())
}

/**
 * The words of the sentences a piece of the page shows: of each block of text that holds a sentence, every word, a word having a letter or a digit in
 * it. A label, a badge, a heading or the hours of a clock is no sentence. What is inside `apart` (a selector: the right column, a table's cells,
 * the words only a screen reader says) is left out, and so are hints, which show only when pointed at.
 */
export function sentenceWords(root: Element, apart?: string): number {
  return blocksOf(root, apart).filter((text) => SENTENCE_END.test(text)).reduce((count, text) => count + wordsIn(text), 0)
}

/** The element that comes next in the page after this one and everything inside it. */
export function elementAfter(element: Element): Element | null {
  for (let at: Element | null = element; at !== null; at = at.parentElement) {
    if (at.nextElementSibling !== null) return at.nextElementSibling
  }
  return null
}

/** The rows of a list, a table or a list of cards, shown or not: a table's header and footer rows are not rows of data. */
export function rowsOf(list: Element): Element[] {
  if (list.tagName === 'TABLE') {
    return [...list.querySelectorAll('tr')].filter((row) => row.closest('table') === list && !['THEAD', 'TFOOT'].includes(row.parentElement?.tagName ?? ''))
  }
  if (list.tagName === 'UL' || list.tagName === 'OL') return [...list.children].filter((child) => child.tagName === 'LI')
  return [...list.children]
}

/** The sentences a text holds: a stop followed by a capital letter or a digit ends one, unless the stop is after an initial ("J.P. Morgan"). */
export function sentencesIn(text: string): number {
  const flat = text.replace(/\s+/g, ' ').trim()
  return flat === '' ? 0 : flat.split(/(?<![\s.:(][A-Z][.!?])(?<=[.!?])\s+(?=[A-Z0-9])/).length
}

/** Every card a piece of the page shows, a card inside a card too. */
export const everyCard = (root: Element): Element[] => [...root.querySelectorAll(CARD)].filter((card) => isShown(card, root))

/** The cards of a column that no other card of it holds, the column itself included when it is a card, and none inside `apart`. */
export function cardsOf(column: Element, apart?: string): Element[] {
  const all = [...(column.matches(CARD) ? [column] : []), ...everyCard(column)].filter((card) => !setApart(card, column, apart))
  return all.filter((card) => !all.some((other) => other !== card && other.contains(card)))
}

/** The buttons a card shows of its own: not those of a card inside it, nor those of a table it holds. Disabled ones are shown, so they count. */
function buttonsOf(card: Element): Element[] {
  return [...card.querySelectorAll(BUTTON)]
    .filter((button) => button.closest(CARD) === card && isShown(button, card) && !setApart(button, card, OF_A_TABLE))
}

/** Of a card's own buttons, how many are its main one and how many are others. */
export function buttonCount(card: Element): { main: number; others: number } {
  const own = buttonsOf(card)
  const main = own.filter((button) => button.matches(MAIN)).length
  return { main, others: own.length - main }
}

/** An element as a failure names it: its tag and its first words, `article "To Broker"`. */
export const nameOf = (element: Element): string => `${element.tagName.toLowerCase()} "${(element.textContent ?? '').trim().slice(0, 30)}"`

/** Each thing in a piece of the page that opens a menu, a list to pick from or a fold, by name. */
export const opensSomething = (root: Element): string[] => [...root.querySelectorAll(OPENS_SOMETHING)].map(nameOf)
