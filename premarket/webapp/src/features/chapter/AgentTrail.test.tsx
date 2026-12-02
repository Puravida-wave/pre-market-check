import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { AgentTrail } from './AgentTrail'

afterEach(cleanup)

const step = (seq: number, patch = {}) => ({ seq, at: '09:00:0' + seq + 'Z', who: 'prices-positions', word: 'Read', text: 'Read inputs/practice/borrow_check.csv', blocked: false, ...patch })

describe('what the agent did', () => {
  it('is closed until it is opened, and then lists the calls in order with their time and who made them', () => {
    render(<AgentTrail steps={[step(1), step(2, { who: 'agent', word: 'Blocked', blocked: true, text: 'Edit borrow_check.csv' })]} />)
    const details = document.querySelector('details') as HTMLDetailsElement
    expect(details.open).toBe(false)
    expect(screen.queryByRole('list', { name: 'What the agents did, in order' })).toBeNull()
    details.open = true
    fireEvent(details, new Event('toggle'))
    const list = screen.getByRole('list', { name: 'What the agents did, in order' })
    const rows = within(list).getAllByRole('listitem')
    expect(rows.map((r) => r.textContent)).toEqual(['09:00:01Zprices-positionsReadRead inputs/practice/borrow_check.csv', '09:00:02ZagentBlockedEdit borrow_check.csv'])
    expect(rows[1]!.getAttribute('data-blocked')).toBe('true')
  })

  it('says so when no call touched the files', () => {
    render(<AgentTrail steps={[]} />)
    const details = document.querySelector('details') as HTMLDetailsElement
    details.open = true
    fireEvent(details, new Event('toggle'))
    expect(screen.getByText('Nothing in the activity log touched these files yet.')).toBeTruthy()
  })
})
