import { act, fireEvent, render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { DataTable, type TableColumn } from './DataTable'

interface Agent {
  name: string
  role: string
  model: string
  tools: string
}

const CHIEF: Agent = { name: 'Chief', role: 'lead', model: 'claude-opus-5-5', tools: 'Read, Grep' }
const HELPER: Agent = { name: 'Systems', role: 'helper', model: 'claude-sonnet-5-5', tools: 'Read' }

const COLUMNS: TableColumn<Agent>[] = [
  { head: 'Agent', names: true, cell: (agent) => agent.name },
  { head: 'Model', cell: (agent) => agent.model },
  { head: 'Tools', cell: (agent) => agent.tools },
  { head: 'Control', panel: false, cell: () => <button type="button">Do something</button> },
]

const table = (rows: Agent[], more?: (agent: Agent) => string) => (
  <DataTable<Agent>
    rows={rows}
    keyOf={(agent) => agent.name}
    columns={COLUMNS}
    opens={{ title: (agent) => `${agent.name}, ${agent.role}`, more: more === undefined ? undefined : (agent) => <p>{more(agent)}</p> }}
  />
)

const panel = () => within(screen.getByRole('dialog'))
const rowButton = (name: string) => screen.getByRole('button', { name })
const pressCancel = () => fireEvent(screen.getByRole('dialog'), new Event('cancel', { cancelable: true }))

describe('a table whose rows open a panel on the right', () => {
  it('makes the name of each row a real button, so that the keyboard reaches it and Enter presses it', () => {
    render(table([CHIEF, HELPER]))
    expect(rowButton('Chief').tagName).toBe('BUTTON')
    expect(within(screen.getByRole('rowheader', { name: 'Systems' })).getByRole('button')).toBe(rowButton('Systems'))
  })

  it('opens the row in a panel titled by the row, and shows every other column with its heading, the name column and the controls left out', () => {
    render(table([CHIEF, HELPER]))
    fireEvent.click(rowButton('Systems'))
    expect(screen.getByRole('heading', { level: 2, name: 'Systems, helper' })).toBeTruthy()
    expect(panel().getAllByRole('term').map((term) => term.textContent)).toEqual(['Model', 'Tools'])
    expect(panel().getAllByRole('definition').map((value) => value.textContent)).toEqual(['claude-sonnet-5-5', 'Read'])
    expect(panel().queryByRole('button', { name: 'Do something' })).toBeNull()
  })

  it('shows what the table adds for the row after its columns', () => {
    render(table([CHIEF, HELPER], (agent) => `More about ${agent.name}.`))
    fireEvent.click(rowButton('Chief'))
    expect(panel().getByText('More about Chief.')).toBeTruthy()
  })

  it('opens nothing for a table that gives no panel: the name stays plain text', () => {
    render(<DataTable<Agent> rows={[CHIEF]} keyOf={(agent) => agent.name} columns={COLUMNS} />)
    expect(screen.queryByRole('button', { name: 'Chief' })).toBeNull()
    expect(screen.getByRole('rowheader', { name: 'Chief' })).toBeTruthy()
  })

  it('closes with Escape and gives the keyboard back to the row that was opened', () => {
    render(table([CHIEF, HELPER]))
    const opener = rowButton('Systems')
    opener.focus()
    fireEvent.click(opener)
    pressCancel()
    expect(screen.queryByRole('dialog')?.hasAttribute('open')).toBeFalsy()
    expect(document.activeElement).toBe(opener)
  })

  it('closes when the address moves to another screen, for a link in the panel leaves the table behind', () => {
    render(table([CHIEF]))
    fireEvent.click(rowButton('Chief'))
    act(() => {
      window.history.pushState(null, '', '#/logs')
      window.dispatchEvent(new HashChangeEvent('hashchange'))
    })
    expect(screen.queryByRole('heading', { level: 2, name: 'Chief, lead' })).toBeNull()
  })

  it('stays open for a change of address it was opened after: only a move away from where it opened closes it', () => {
    render(table([CHIEF]))
    fireEvent.click(rowButton('Chief'))
    act(() => {
      window.dispatchEvent(new HashChangeEvent('hashchange'))
    })
    expect(screen.getByRole('heading', { level: 2, name: 'Chief, lead' })).toBeTruthy()
  })

  it('follows the row while the server sends it again: the panel shows the new words, and closes when the row is gone', () => {
    const { rerender } = render(table([CHIEF, HELPER]))
    fireEvent.click(rowButton('Systems'))
    rerender(table([CHIEF, { ...HELPER, tools: 'Read, Glob' }]))
    expect(panel().getByText('Read, Glob')).toBeTruthy()
    rerender(table([CHIEF]))
    expect(screen.queryByRole('heading', { level: 2, name: 'Systems, helper' })).toBeNull()
  })

  it('opens the row that was pressed when the server lists two rows alike', () => {
    render(table([{ ...CHIEF, tools: 'first' }, { ...CHIEF, tools: 'second' }]))
    fireEvent.click(screen.getAllByRole('button', { name: 'Chief' })[1] ?? document.body)
    expect(panel().getByText('second')).toBeTruthy()
  })
})
