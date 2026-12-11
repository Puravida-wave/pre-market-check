import { configure, getConfig, render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { Paged } from '../components/Paged'
import { notShown, onEveryPage, until } from './test/page'

/** A table of sixty rows of the day, in pages of 25: three pages, the last of ten. */
const ROWS = Array.from({ length: 60 }, (_, at) => `Row ${at + 1} of the day`)

function drawTable(rows: readonly string[]): void {
  render(
    <main>
      <Paged rows={rows}>{(page) => <ul>{page.map((row) => <li key={row}>{row}</li>)}</ul>}</Paged>
    </main>,
  )
}

describe('what a page shows when its table is in pages of 25 rows', () => {
  it('counts a text as shown when any page of the table holds it, the first, a middle one or the last', () => {
    drawTable(ROWS)
    expect(notShown(['Row 1 of the day', 'Row 30 of the day', 'Row 60 of the day'])).toEqual([])
  })

  it('still names a text that no page holds, and one that is only part of a row\'s words', () => {
    drawTable(ROWS)
    expect(notShown(['Row 61 of the day', 'Row 6 of', 'Row 1 of the day'])).toEqual(['Row 61 of the day'])
  })

  it('leaves the table on its first page, as it found it, so a second look sees what the first saw', () => {
    drawTable(ROWS)
    notShown(['Row 60 of the day'])
    expect(screen.getByText('Row 1 of the day')).toBeTruthy()
    expect(screen.queryByText('Row 60 of the day')).toBeNull()
    expect(notShown(['Row 60 of the day'])).toEqual([])
  })

  it('gives what any look sees on each page in turn, the first page first, and leaves the table on its first page', () => {
    drawTable(ROWS)
    const firstRow = (): string => screen.getAllByRole('listitem')[0]?.textContent ?? ''
    expect(onEveryPage(firstRow)).toBe('Row 1 of the day Row 26 of the day Row 51 of the day')
    expect(firstRow()).toBe('Row 1 of the day')
  })

  it('leaves a part alone whose pages the server turns: its Next 25 reads from the server and turns nothing at once', () => {
    render(
      <main>
        <p>Row 1 of the day</p>
        <section aria-labelledby="history"><h2 id="history">History</h2><p>Row 60 of the history</p><button type="button">Next 25</button></section>
      </main>,
    )
    expect(notShown(['Row 1 of the day', 'Row 60 of the history', 'Row 35 of the history'])).toEqual(['Row 35 of the history'])
  })

  it('reads a table of one page as it is, with no page to turn', () => {
    drawTable(ROWS.slice(0, 3))
    expect(screen.queryByRole('button', { name: /Next/ })).toBeNull()
    expect(notShown(['Row 3 of the day', 'Row 4 of the day'])).toEqual(['Row 4 of the day'])
  })

  it('says which press turned nothing, and does not loop, when a Next 25 leaves the page as it was', () => {
    render(<main><p>Row 1 of the day</p><button type="button">Next 25</button></main>)
    expect(() => notShown(['Row 1 of the day'])).toThrow('Pressing "Next 25" turned no page.')
  })

  it('waits for a table that turns its pages and ends with the reason when a text never comes, and does not wait for ever', async () => {
    const was = getConfig().asyncUtilTimeout
    configure({ asyncUtilTimeout: 400 })
    try {
      drawTable(ROWS)
      await expect(until(() => expect(notShown(['Row 61 of the day'])).toEqual([]))).rejects.toThrow('Row 61 of the day')
    } finally {
      configure({ asyncUtilTimeout: was })
    }
  })
})
