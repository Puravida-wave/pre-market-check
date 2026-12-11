import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { LooseProblems } from './LooseProblems'
import { Unread } from './Unread'

const problems = [
  { part: 'hold_or_trade', sentence: 'feedback/board_decisions.json is not valid JSON.' },
  { part: 'notes', sentence: 'feedback/notes/practice.json could not be opened.' },
]

describe('a part the server could not read', () => {
  it('says so in the server\'s own sentence, in a group named for the part in words', () => {
    render(<Unread part="hold_or_trade" problems={problems} />)
    const group = screen.getByRole('group', { name: 'hold or trade could not be read' })
    expect(group.textContent).toBe('Could not be read. feedback/board_decisions.json is not valid JSON.')
  })

  it('says every sentence the server gave for the part, and none it gave for another', () => {
    render(<Unread part="notes" problems={[...problems, { part: 'notes', sentence: 'A second thing went wrong.' }]} />)
    expect(screen.getAllByText(/Could not be read\./)).toHaveLength(2)
    expect(screen.queryByText(/board_decisions/)).toBeNull()
  })

  it('says that the server gave no sentence when it gave none, and never leaves the place blank', () => {
    render(<Unread part="clock" problems={[]} />)
    expect(screen.getByText('This part could not be read, and the server did not say why.')).toBeTruthy()
  })
})

describe('what the server could not read, for a part the screen has no place for', () => {
  it('names the part and gives the server\'s sentence at the top', () => {
    render(<LooseProblems problems={problems} shown={['notes']} />)
    const list = screen.getByRole('list', { name: 'What could not be read' })
    expect(list.textContent).toBe('hold or trade: feedback/board_decisions.json is not valid JSON.')
  })

  it('draws nothing when every problem is said in its own place', () => {
    const { container } = render(<LooseProblems problems={problems} shown={['hold_or_trade', 'notes']} />)
    expect(container.textContent).toBe('')
  })
})
