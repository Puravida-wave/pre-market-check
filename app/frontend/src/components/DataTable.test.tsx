import { fireEvent, render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { declarationsOf } from '../test/css'
import { nth } from '../test/parts'
import { DataTable } from './DataTable'
import sheet from './table.css?raw'

interface Row {
  name: string
  count: number
}

const rowsOf = (how: number): Row[] => Array.from({ length: how }, (_, at) => ({ name: `row-${at + 1}`, count: at }))

const table = (rows: Row[], following?: boolean) => (
  <DataTable<Row>
    rows={rows}
    keyOf={(row) => row.name}
    following={following}
    columns={[
      { head: 'Name', names: true, cell: (row) => row.name },
      { head: 'Count', figure: true, cell: (row) => row.count },
    ]}
  />
)

const bodyRows = () => within(screen.getByRole('table')).getAllByRole('row').slice(1)

describe('a table of the server\'s rows', () => {
  it('has a heading for each column, and the first cell of a row names the row', () => {
    render(table(rowsOf(2)))
    expect(screen.getAllByRole('columnheader').map((head) => head.textContent)).toEqual(['Name', 'Count'])
    expect(screen.getByRole('rowheader', { name: 'row-2' })).toBeTruthy()
  })

  it('sets a figure to the right', () => {
    render(table(rowsOf(1)))
    expect(screen.getByRole('cell', { name: '0' }).className).toBe('num')
    expect(screen.getByRole('columnheader', { name: 'Count' }).className).toBe('num')
  })

  it('keeps a short column to one line, with its heading: a column marked one-line is on the class the sheet keeps from wrapping', () => {
    render(
      <DataTable<Row>
        rows={rowsOf(1)}
        keyOf={(row) => row.name}
        columns={[{ head: 'Name', names: true, cell: (row) => row.name }, { head: 'Status', oneLine: true, cell: () => 'Not run yet' }]}
      />,
    )
    expect(screen.getByRole('cell', { name: 'Not run yet' }).className).toBe('dx-one-line')
    expect(screen.getByRole('columnheader', { name: 'Status' }).className).toBe('dx-one-line')
    expect(screen.getByRole('columnheader', { name: 'Name' }).className).toBe('')
    expect(declarationsOf(sheet, '.dx-table .dx-one-line')?.get('white-space')).toBe('nowrap')
  })

  it('shows every row in the order the server gave it, and a row that comes twice is two rows', () => {
    render(table([{ name: 'a', count: 1 }, { name: 'a', count: 2 }]))
    expect(bodyRows().map((row) => row.textContent)).toEqual(['a1', 'a2'])
  })
})

describe('the pages of a table', () => {
  it('are 25 rows each, with Next 25 under the first', () => {
    render(table(rowsOf(30)))
    expect(bodyRows()).toHaveLength(25)
    expect(screen.getByRole('button', { name: 'Next 25' })).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'First 25' })).toBeNull()
  })

  it('go to the rest with Next 25, and back to the first 25 with First 25', () => {
    render(table(rowsOf(30)))
    fireEvent.click(screen.getByRole('button', { name: 'Next 25' }))
    expect(bodyRows().map((row) => within(row).getByRole('rowheader').textContent)).toEqual(['row-26', 'row-27', 'row-28', 'row-29', 'row-30'])
    expect(screen.queryByRole('button', { name: 'Next 25' })).toBeNull()
    fireEvent.click(screen.getByRole('button', { name: 'First 25' }))
    expect(bodyRows()).toHaveLength(25)
  })

  it.each([0, 1, 25])('have no button at all for %i rows: nothing is offered that has no rows behind it', (how) => {
    render(table(rowsOf(how)))
    expect(screen.queryByRole('button')).toBeNull()
    expect(bodyRows()).toHaveLength(how)
  })

  it('have the next page only when it holds a row: 26 rows are two pages, 50 rows are two', () => {
    const { unmount } = render(table(rowsOf(50)))
    fireEvent.click(screen.getByRole('button', { name: 'Next 25' }))
    expect(bodyRows()).toHaveLength(25)
    expect(screen.queryByRole('button', { name: 'Next 25' })).toBeNull()
    unmount()
    render(table(rowsOf(26)))
    fireEvent.click(screen.getByRole('button', { name: 'Next 25' }))
    expect(bodyRows()).toHaveLength(1)
  })

  it('stay on the page a person turned to when the server sends the rows again', () => {
    const { rerender } = render(table(rowsOf(30)))
    fireEvent.click(screen.getByRole('button', { name: 'Next 25' }))
    rerender(table(rowsOf(31)))
    expect(bodyRows()).toHaveLength(6)
  })
})

describe('a table that grows at its end while it is read', () => {
  it('starts on the last page and stays on it as rows are added, so that the newest row is on screen', () => {
    const { rerender } = render(table(rowsOf(30), true))
    expect(bodyRows()).toHaveLength(5)
    rerender(table(rowsOf(60), true))
    expect(within(nth(bodyRows(), -1)).getByRole('rowheader').textContent).toBe('row-60')
    expect(bodyRows()).toHaveLength(10)
  })

  it('stays where a person turned to the first page', () => {
    const { rerender } = render(table(rowsOf(30), true))
    fireEvent.click(screen.getByRole('button', { name: 'First 25' }))
    rerender(table(rowsOf(60), true))
    expect(within(nth(bodyRows(), 0)).getByRole('rowheader').textContent).toBe('row-1')
  })
})
