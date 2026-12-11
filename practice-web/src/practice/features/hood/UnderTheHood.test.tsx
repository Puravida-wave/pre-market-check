import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../../../shared/api'
import { ApiError } from '../../../shared/api/errors'
import { practiceFacts, practiceRun } from '../../test/practiceFixtures'
import { UnderTheHood } from './UnderTheHood'

vi.mock('../../../shared/api', () => ({ api: { source: vi.fn() } }))

const source = (path: string) => ({ path, lines: ['import json', '', 'def check(rows):', '    # Error is the only level that blocks', "    BLOCKING = {'Error'}", '    return rows', '', '# the end'] })

beforeEach(() => vi.mocked(api.source).mockImplementation(async (path) => source(path)))
afterEach(() => {
  cleanup()
  vi.clearAllMocks()
})

const open = () => {
  const details = document.querySelector('details') as HTMLDetailsElement
  details.open = true
  fireEvent(details, new Event('toggle'))
}

describe('under the hood', () => {
  it('is closed to begin with, and reads nothing from the server until it is opened', () => {
    render(<UnderTheHood chapter={1} facts={practiceFacts()} />)
    expect((document.querySelector('details') as HTMLDetailsElement).open).toBe(false)
    expect(screen.getByText('Under the hood')).toBeTruthy()
    expect(api.source).not.toHaveBeenCalled()
  })

  it('shows the piece of the system with the matching lines marked, its path, and a line of plain words', async () => {
    render(<UnderTheHood chapter={1} facts={practiceFacts()} />)
    open()
    const piece = screen.getByRole('region', { name: 'The alert check' })
    expect(within(piece).getByText('premarket/checks/check_05_alerts.py')).toBeTruthy()
    expect(within(piece).getByText(/A level it does not list never blocks/)).toBeTruthy()
    const code = await within(piece).findByRole('list', { name: 'premarket/checks/check_05_alerts.py, the lines that matter' })
    expect(api.source).toHaveBeenCalledWith('premarket/checks/check_05_alerts.py')
    const marked = within(code).getAllByRole('listitem').filter((li) => li.getAttribute('data-hit'))
    expect(marked.map((li) => li.textContent)).toEqual(['4    # Error is the only level that blocks', "5    BLOCKING = {'Error'}"])
  })

  it('says "Not available yet" for a file the server does not hand out', async () => {
    vi.mocked(api.source).mockRejectedValueOnce(new ApiError(404, 'not_found', 'Not found'))
    render(<UnderTheHood chapter={1} facts={practiceFacts()} />)
    open()
    expect(await screen.findByText('Not available yet.')).toBeTruthy()
  })

  it('shows what the app already holds without asking the server: the run\'s clock and phase in chapter 2', async () => {
    render(<UnderTheHood chapter={2} facts={practiceFacts({ run: practiceRun() })} />)
    open()
    const piece = screen.getByRole('region', { name: 'run.json' })
    expect(within(piece).getAllByRole('listitem').map((li) => li.textContent).join('|')).toContain('"phase"')
    await waitFor(() => expect(api.source).toHaveBeenCalledTimes(1))   // only the loader is a file
    expect(api.source).toHaveBeenCalledWith('premarket/core/csvio.py')
  })

  it('says there is nothing to show until the system has run, for a piece made from a run', () => {
    render(<UnderTheHood chapter={2} facts={practiceFacts()} />)
    open()
    expect(screen.getByText('Nothing to show until the system has run.')).toBeTruthy()
  })

  it('has nothing to show for a chapter with no piece', () => {
    render(<UnderTheHood chapter={9} facts={practiceFacts()} />)
    expect(screen.queryByText('Under the hood')).toBeNull()
  })
})
