import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { EmptyOr } from './EmptyOr'
import { RecordPart } from './RecordPart'

interface Row {
  id: string
  words: string
}

const columns = [
  { head: 'Row', names: true, cell: (row: Row) => row.id },
  { head: 'Words', cell: (row: Row) => row.words },
]

const part = (rows: Row[] | null, problems: { part: string; sentence: string }[] = []) => render(
  <RecordPart<Row>
    title="Notes"
    part="notes"
    rows={rows}
    none="No note is on record."
    problems={problems}
    columns={columns}
    keyOf={(row) => row.id}
    note="Newest first."
  />,
)

describe('a part that holds one list of the server\'s as a table', () => {
  it('is a card headed by its title, with the line that says what it holds, and the rows as a table', () => {
    part([{ id: '1', words: 'first' }, { id: '2', words: 'second' }])
    const card = within(screen.getByRole('region', { name: 'Notes' }))
    expect(card.getByText('Newest first.')).toBeTruthy()
    expect(card.getAllByRole('row').map((row) => row.textContent)).toEqual(['RowWords', '1first', '2second'])
  })

  it('says in one plain line that there is none, and draws no table, for a list that is empty', () => {
    part([])
    expect(screen.getByText('No note is on record.')).toBeTruthy()
    expect(screen.queryByRole('table')).toBeNull()
  })

  it('says in the server\'s sentence that it could not be read, never that there is none, for a list that is null', () => {
    part(null, [{ part: 'notes', sentence: 'feedback/notes/practice.json is not valid JSON.' }])
    expect(screen.getByText('feedback/notes/practice.json is not valid JSON.')).toBeTruthy()
    expect(screen.queryByText('No note is on record.')).toBeNull()
    expect(screen.queryByRole('table')).toBeNull()
  })
})

describe('a text or the word for its absence', () => {
  it('shows the text as it is', () => {
    render(<p><EmptyOr text="125,000,000" /></p>)
    expect(screen.getByText('125,000,000')).toBeTruthy()
  })

  it('says "missing", or the word given, for a blank and for a text the server did not send, and never 0', () => {
    render(<p><EmptyOr text="" /><EmptyOr text={null} word="blank" /></p>)
    expect(screen.getByText('missing')).toBeTruthy()
    expect(screen.getByText('blank')).toBeTruthy()
    expect(screen.queryByText('0')).toBeNull()
  })
})
