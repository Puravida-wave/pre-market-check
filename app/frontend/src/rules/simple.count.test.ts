import { describe, expect, it } from 'vitest'
import { buttonCount, cardsOf, elementAfter, isShown, opensSomething, rowsOf, sentencesIn, sentenceWords, TABLE_CELL } from './simple.count'
import { listsIn, measure } from './simple.reading'

/** A page from a string of HTML, read by the parser and not put into a live page. */
function pageOf(html: string): Document {
  return new DOMParser().parseFromString(`<body>${html}</body>`, 'text/html')
}

const one = (page: Document, selector: string): Element => {
  const found = page.querySelector(selector)
  if (found === null) throw new Error(`The sample has no ${selector}.`)
  return found
}

const mainOf = (html: string): Element => one(pageOf(`<main>${html}</main>`), 'main')
const wordsOf = (html: string, apart?: string): number => sentenceWords(mainOf(html), apart)

describe('the words of sentences a person sees', () => {
  it('counts every word of a block that holds a sentence, and none of a label, a badge, a heading or the hours of a clock', () => {
    expect(wordsOf('<h2>Checks by region</h2><p>Two words.</p><p><b>Could not</b> be read. Ask</p><span>Not ready</span><ol><li>07:00</li></ol>')).toBe(7)
  })

  it('counts the words that are shown and not the ones that are taken out of sight', () => {
    expect(wordsOf('<p>Two words.</p><p hidden>Not these.</p><p style="display: none">Nor yet.</p><dialog><p>Shut dialog words.</p></dialog>')).toBe(2)
  })

  it('leaves out hints, which show only when pointed at, and the words of a select or a text box', () => {
    const hinted = '<p title="A hint of five words." aria-label="Three more here.">One.</p>'
    expect(wordsOf(`${hinted}<select><option>London.</option></select><textarea>Typed.</textarea>`)).toBe(1)
  })

  it('leaves out what is set apart: the cells of a table and the words only a screen reader says', () => {
    const page = '<p>Shown here.</p><table><tr><th>A head.</th><td>A cell of words.</td></tr></table><span class="sr-only">Heard only.</span>'
    expect(wordsOf(page, `${TABLE_CELL}, .sr-only`)).toBe(2)
    expect(wordsOf(page)).toBe(2 + 2 + 4 + 2)
  })

  it('says a node is hidden when anything around it is', () => {
    const page = pageOf('<main><div hidden><button id="a">A</button></div><button id="b">B</button></main>')
    expect(isShown(one(page, '#a'), one(page, 'main'))).toBe(false)
    expect(isShown(one(page, '#b'), one(page, 'main'))).toBe(true)
  })
})

describe('the cards and their buttons', () => {
  it('counts the main button and the others of a card, a disabled one and a link drawn as a button too', () => {
    const buttons = '<button class="btn btn-primary">Approve</button><button aria-disabled="true">Reject</button><a class="btn" href="#/x">Open</a>'
    expect(buttonCount(one(pageOf(`<article>${buttons}</article>`), 'article'))).toEqual({ main: 1, others: 2 })
  })

  it('leaves to a card inside the card its own buttons, and to a table its rows and its line of pages', () => {
    const inner = '<article id="in"><button class="btn-primary">Approve</button><button>Reject</button></article>'
    const table = '<table><tr><td><button>Set</button></td></tr></table><p class="dx-pager"><button>Next 25</button></p>'
    const page = pageOf(`<section class="dx-part" id="out"><button>Open</button>${inner}${table}</section>`)
    expect([buttonCount(one(page, '#out')), buttonCount(one(page, '#in'))]).toEqual([{ main: 0, others: 1 }, { main: 1, others: 1 }])
  })

  it('counts the cards of a column that no card of it holds, the column itself when it is one, and none set apart', () => {
    const right = '<aside><section class="dx-part">c</section></aside>'
    const page = pageOf(`<main><section class="dx-part"><article>a</article></section><article>b</article>${right}</main>`)
    expect(cardsOf(one(page, 'main'), 'aside')).toHaveLength(2)
    expect(cardsOf(one(pageOf('<aside class="dx-lg-card"><article>row</article></aside>'), 'aside'))).toHaveLength(1)
  })
})

describe('what opens something', () => {
  it('finds a select, a list of suggestions, a menu, a popup, a disclosure and a fold, and nothing in a bar of links and buttons', () => {
    const opens = '<select></select><input list="l"><div role="menu"></div><button aria-haspopup="menu">M</button><button aria-expanded="false">F</button>'
    expect(opensSomething(mainOf(`${opens}<details><summary>S</summary></details>`))).toHaveLength(7)
    expect(opensSomething(mainOf('<nav><a href="#/today">Today</a></nav><button aria-pressed="true">Run steps</button>'))).toEqual([])
  })
})

describe('the shape of a screen', () => {
  it('finds the element after a title, in the same parent or, at its end, after the parent', () => {
    const page = pageOf('<div><h1 id="t">T</h1><p id="p">First</p></div><div><section><h1 id="u">U</h1></section><p id="q">Next</p></div>')
    expect(elementAfter(one(page, '#t'))?.id).toBe('p')
    expect(elementAfter(one(page, '#u'))?.id).toBe('q')
  })

  it('counts the rows of a list, of a table and of a list of cards, not those of a nested list or a header', () => {
    const lists = '<ul id="l"><li>a<ul><li>nested</li></ul></li><li>b</li></ul><div id="c"><article>1</article><article>2</article></div>'
    const withHead = '<table id="t"><thead><tr><th>h</th></tr></thead><tbody><tr><td>1</td></tr><tr><td>2</td></tr></tbody></table>'
    const page = pageOf(`${lists}${withHead}<table id="n"><tr><td>1</td></tr></table>`)
    expect(['#l', '#t', '#n', '#c'].map((at) => rowsOf(one(page, at)).length)).toEqual([2, 2, 1, 2])
  })

  it('counts the sentences of a text: a stop and a capital or a digit end one, an initial does not', () => {
    const initials = 'Ana Ruiz, J.P. Morgan desk, decided at 07:45. Ready?'
    const counts = ['Two markets wait.', '3 markets to hold. 2 drafts to decide.', initials, 'e.g. this one', '', 'It is 2.5 minutes.']
    expect(counts.map(sentencesIn)).toEqual([1, 2, 2, 1, 0, 1])
  })
})

describe('the reading of a whole page', () => {
  it('counts the bar, the title, the answer, the lists, the cards, the columns and the words', () => {
    const bar = '<header><nav><a href="#/today">Today</a><a href="#/run">Run</a></nav><button aria-haspopup="menu">More</button></header>'
    const head = '<main><h1>Board</h1><p data-first-answer>London is not ready.</p>'
    const body = '<ul><li>One</li><li>Two</li></ul><article><button class="btn-primary">Open</button></article>'
    const reading = measure(pageOf(`${bar}${head}${body}<aside><section class="dx-part">x</section></aside></main>`))
    expect(reading).toMatchObject({ tabs: 2, barMenus: ['button "More"'], titles: 1, answer: 'London is not ready.', answerFollowsTitle: true })
    expect(reading).toMatchObject({ words: 4, middleCards: 1, rightCards: 1, dropdowns: ['button "More"'] })
    expect([reading.lists.map((list) => list.rows), reading.cards.map((card) => card.main)]).toEqual([[2], [1, 0]])
  })

  it('says when the answer does not follow the title', () => {
    expect(measure(pageOf('<main><h1>T</h1><div>A table first</div><p data-first-answer>Late</p></main>')).answerFollowsTitle).toBe(false)
  })

  it('lists the lists and tables of a piece of the page by name', () => {
    expect(listsIn(mainOf('<ol><li>a</li></ol>'))).toEqual([{ label: 'ol "a"', rows: 1 }])
  })
})
