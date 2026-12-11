import { cleanup, render, screen } from '@testing-library/react'
import { useState } from 'react'
import { afterEach, describe, expect, it } from 'vitest'
import { Paged } from '../components/Paged'
import { pressNext } from './simple.pages'

afterEach(cleanup)

const rows = (count: number): string[] => Array.from({ length: count }, (_, at) => `row ${at}`)

function mainOf(page: React.ReactNode): HTMLElement {
  const { container } = render(<main>{page}</main>)
  const main = container.querySelector('main')
  if (main === null) throw new Error('The sample drew no main.')
  return main
}

/** A table drawn as the screens draw one: Paged, with a row for each of `count`. */
const table = (count: number) => (
  <Paged rows={rows(count)}>{(page) => <table><tbody>{page.map((row) => <tr key={row}><td>{row}</td></tr>)}</tbody></table>}</Paged>
)

/** A line that says one number and shows another: what the limit is there to stop. */
function Lying() {
  return (
    <>
      <ul><li>a</li><li>b</li></ul>
      <p><button type="button">Next 25</button></p>
    </>
  )
}

/** How long a line that lies is given to show other rows in these samples: a screen that never changes is found without the wait the real screens have. */
const BRIEFLY_MS = 50

/**
 * A table the server turns the pages of, as the History part is: a press of Next 25 draws the part as being read, and once `answer` is in (the test says
 * when) draws the next page, its rows and its line of pages new elements. The table and the line stand side by side in the part, as the screens' own do.
 */
function ServerPaged({ answer }: { answer: Promise<void> }) {
  const [page, setPage] = useState(1)
  const [reading, setReading] = useState(false)
  const turn = () => {
    setReading(true)
    answer.then(() => {
      setPage(2)
      setReading(false)
    })
  }
  if (reading) return <section><p>Reading the history.</p></section>
  const lines = rows(25).map((row) => `page ${page} ${row}`)
  return (
    <section>
      <table><tbody>{lines.map((line) => <tr key={line}><td>{line}</td></tr>)}</tbody></table>
      <p className="dx-pager">{page === 1 ? <button type="button" onClick={turn}>Next 25</button> : <button type="button">First 25</button>}</p>
    </section>
  )
}

describe('the lines "Next 25"', () => {
  it('presses each line and says how many rows the table showed before and shows after, and that they are other rows', async () => {
    expect(await pressNext(mainOf(table(28)))).toEqual([{ claimed: 25, table: true, before: 25, after: 3, moved: true }])
  })

  it('finds no line under a table of one page', async () => {
    expect(await pressNext(mainOf(table(25)))).toEqual([])
  })

  it('reads a list of cards as a list that is not a table', async () => {
    const cards = <Paged rows={rows(8)} size={6}>{(page) => <div>{page.map((row) => <article key={row}>{row}</article>)}</div>}</Paged>
    expect(await pressNext(mainOf(cards))).toEqual([{ claimed: 6, table: false, before: 6, after: 2, moved: true }])
  })

  it('shows a line that claims a page over a list of two that does not move', async () => {
    expect(await pressNext(mainOf(<Lying />), BRIEFLY_MS)).toEqual([{ claimed: 25, table: true, before: 2, after: 2, moved: false }])
  })

  it('reads the rows past a panel that is shut and stands between them and the line: it holds what a row opens, and is no row', async () => {
    const opens = (
      <section><table><tbody><tr><td>a</td></tr></tbody></table><dialog /><p className="dx-pager"><button type="button">Next 25</button></p></section>
    )
    expect(await pressNext(mainOf(opens), BRIEFLY_MS)).toEqual([{ claimed: 25, table: true, before: 1, after: 1, moved: false }])
  })

  it('waits for the server to turn the page, and reads the rows that stand under the new line once they are drawn', async () => {
    let turned: () => void = () => undefined
    const answer = new Promise<void>((resolve) => {
      turned = resolve
    })
    const pressing = pressNext(mainOf(<ServerPaged answer={answer} />))
    await screen.findByText('Reading the history.')
    turned()
    expect(await pressing).toEqual([{ claimed: 25, table: true, before: 25, after: 25, moved: true }])
  })

  it('does not wait for ever for a page the server never turns: it says the rows are the same', async () => {
    const stuck = <section><table><tbody><tr><td>a</td></tr></tbody></table><p className="dx-pager"><button type="button">Next 25</button></p></section>
    expect(await pressNext(mainOf(stuck), BRIEFLY_MS)).toEqual([{ claimed: 25, table: true, before: 1, after: 1, moved: false }])
  })
})
