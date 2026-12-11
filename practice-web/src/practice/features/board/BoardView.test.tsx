import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../../../shared/api'
import { ApiError } from '../../../shared/api/errors'
import type { Board } from '../../../shared/api/types'
import { deskStore } from '../../state/desk'
import { liveStore } from '../../state/live'
import { real } from '../../test/real'
import { BoardView } from './BoardView'

vi.mock('../../../shared/api', () => ({ api: { board: vi.fn(), decideBoard: vi.fn() } }))

// The boards are the ones the server sent on the practice morning: after the checks (the agents not started), after the saved run, and at 14:15.
const board = real.board.checks

beforeEach(() => {
  sessionStorage.clear()
  deskStore.set({ desk: real.desk.saved, me: null })
  liveStore.set({ connection: 'live', runs: {}, agent: null })
  vi.mocked(api.board).mockResolvedValue(board)
})
afterEach(() => {
  cleanup()
  vi.clearAllMocks()
})

const show = (onOpenFile = vi.fn()) => {
  render(<BoardView day="practice" onOpenFile={onOpenFile} />)
  return onOpenFile
}
const market = (name: string) => screen.findByRole('region', { name })

describe('the 07:55 board', () => {
  it('shows each market with the status code set, in words, and the time the board is for', async () => {
    show()
    expect(within(await market('London')).getByText('Not ready')).toBeTruthy()
    expect(within(screen.getByRole('region', { name: 'New York' })).getByText('Not due yet')).toBeTruthy()
    expect(within(screen.getByRole('region', { name: 'Tokyo' })).getByText('Closed')).toBeTruthy()
    expect(screen.getByRole('heading', { name: 'The board · 07:55' })).toBeTruthy()
    expect(api.board).toHaveBeenCalledWith('practice')
  })

  it('shows a market with nothing open as Ready, with no list of exceptions and no word about blockers', async () => {
    show()
    const xetra = await market('Xetra')
    expect(within(xetra).getByText('Ready')).toBeTruthy()
    expect(within(xetra).queryByText('Ready with exceptions')).toBeNull()
    expect(xetra.querySelector('ul')).toBeNull()
    expect(within(xetra).queryByText('No blockers.')).toBeNull()
  })

  it('says Ready with exceptions for a market that has something to see and nothing that stops it', async () => {
    const withException: Board = { ...board, markets: board.markets.map((m) => (m.mic === 'XETR' ? { ...m, blockers: [{ ...board.markets[2]!.blockers[3]!, blocks: false }] } : m)) }
    vi.mocked(api.board).mockResolvedValue(withException)
    show()
    const xetra = await market('Xetra')
    expect(within(xetra).getByText('Ready with exceptions')).toBeTruthy()
    expect(within(xetra).queryByText('Stops this market')).toBeNull()
    expect(within(xetra).getByText('To see, not stopping it')).toBeTruthy()
  })

  it('lists what stops a market apart from what the desk only wants to see, each with its file and line, its owner and the next step', async () => {
    const open = show()
    const newYork = await market('New York')
    const [stops, sees] = within(newYork).getAllByRole('list')
    expect(within(stops!).getAllByText(/Owner/).map((p) => p.closest('li')!.querySelector('.board-blocker-text')!.textContent)).toHaveLength(3)
    expect(stops!.textContent).toContain('instruction RI-000782')
    expect(sees!.textContent).toContain('AAPL.OQ')
    expect(within(newYork).getByText('Stops this market')).toBeTruthy()
    expect(within(newYork).getByText('To see, not stopping it')).toBeTruthy()
    expect(within(stops!).getAllByText('ATI').length).toBeGreaterThan(0)
    expect(within(stops!).getAllByText(/Check again before it opens\./).length).toBe(2)
    fireEvent.click(within(newYork).getByRole('button', { name: 'Open risk_instructions.csv at line 3' }))
    expect(open).toHaveBeenCalledWith({ file: 'risk_instructions.csv', line: 3 })
  })

  it('says in the first line whether the agents ran, with the server\'s sentence', async () => {
    show()
    const line = await screen.findByLabelText('The agents')
    expect(within(line).getByText('Agents not started')).toBeTruthy()
    expect(line.textContent).toContain('The agents have not started, so these are the findings of code alone.')
  })

  it('says every finding of code is not looked into yet while the agents have not written', async () => {
    show()
    const london = await market('London')
    expect(within(london).getByText('Not looked into yet.')).toBeTruthy()
    expect(within(london).queryByText('AGENTS')).toBeNull()
  })

  it('shows the note of each finding that passed, even while other findings are out of date: the server holds a note finding by finding', async () => {
    const blockers = real.board.outOfDate.markets.flatMap((m) => m.blockers)
    expect(blockers.every((b) => b.looked_into && b.note_checked && b.note_held === null && typeof b.agent_note === 'string')).toBe(true)
    vi.mocked(api.board).mockResolvedValue(real.board.outOfDate)
    show()
    const london = await market('London')
    expect(within(london).getByText('AGENTS')).toBeTruthy()
    expect(within(london).queryByText('The agents wrote about this. Their note has not passed the number check yet.')).toBeNull()
  })

  it("shows why a note is held, in the server's words, in place of the note: the held finding is out of date and nothing else is held", async () => {
    // The practice board has no borrow line, so the held note is made here from a real blocker, with the sentence the server gives for a finding that moved.
    const why = 'This note is out of date: it was written before a setting moved (the borrow limit was not set and is now 0.85). Run the agent again.'
    const held: Board = { ...real.board.outOfDate, markets: real.board.outOfDate.markets.map((m) => (m.mic === 'XLON' ? { ...m, blockers: m.blockers.map((b) => ({ ...b, note_checked: false, agent_note: null, note_held: why })) } : m)) }
    vi.mocked(api.board).mockResolvedValue(held)
    show()
    const london = await market('London')
    expect(within(london).getByText(why)).toBeTruthy()
    expect(within(london).queryByText('AGENTS')).toBeNull()
    expect(within(london).queryByText('Not looked into yet.')).toBeNull()
    const newYork = await market('New York')
    expect(within(newYork).getAllByText('AGENTS').length).toBeGreaterThan(0)
  })

  it('never shows a note without the number check behind it, whatever is sent with it', async () => {
    const unchecked: Board = { ...real.board.saved, markets: real.board.saved.markets.map((m) => ({ ...m, blockers: m.blockers.map((b) => ({ ...b, note_checked: false })) })) }
    expect(unchecked.markets[0]!.blockers[0]!.agent_note).toBeTruthy()
    vi.mocked(api.board).mockResolvedValue(unchecked)
    show()
    const london = await market('London')
    expect(within(london).queryByText('AGENTS')).toBeNull()
    expect(london.textContent).not.toContain(unchecked.markets[0]!.blockers[0]!.agent_note!.slice(0, 30))
    expect(within(london).getByText('The agents wrote about this. Their note has not passed the number check yet.')).toBeTruthy()
  })

  it('has no banner that holds every note back while the number check is out of date: only the notes of the findings that moved are held', async () => {
    liveStore.set({ connection: 'live', runs: { practice: { status: 'ready', data: real.run.outOfDate, error: null } }, agent: null })
    vi.mocked(api.board).mockResolvedValue(real.board.outOfDate)
    show()
    const london = await market('London')
    expect(screen.queryByText("The agents' notes are held back.")).toBeNull()
    expect(within(london).getByText('AGENTS')).toBeTruthy()
  })

  it('says nothing of the sort while the number check has passed, or has not run', async () => {
    liveStore.set({ connection: 'live', runs: { practice: { status: 'ready', data: real.run.saved, error: null } }, agent: null })
    vi.mocked(api.board).mockResolvedValue(real.board.saved)
    show()
    await market('London')
    expect(screen.queryByText("The agents' notes are held back.")).toBeNull()
  })

  it('shows a note that has passed the number check as the agents\' words, apart from the line code wrote, and says the notes are the saved run\'s', async () => {
    vi.mocked(api.board).mockResolvedValue(real.board.saved)
    show()
    const london = await market('London')
    const [item] = within(london).getAllByRole('listitem')
    expect(within(item!).getByText('CODE').parentElement!.textContent).toContain('Critical alert (Feed), not acknowledged')
    const agents = within(item!).getByText('AGENTS').parentElement!
    expect(agents.textContent).toContain(real.raw.boardSaved.markets[0]!.blockers[0]!.agent_note!)
    expect(agents).not.toBe(within(item!).getByText('CODE').parentElement)
    expect(within(london).queryByText('Not looked into yet.')).toBeNull()
    expect(within(london).queryByText(/has not passed the number check/)).toBeNull()
    const line = screen.getByLabelText('The agents')
    expect(within(line).getByText('Saved run')).toBeTruthy()
    expect(line.textContent).toContain('the agents did not run on this machine')
    expect(line.textContent).not.toContain('Agents ran')
  })

  it('says the agents are off, unavailable or over their limit in the server\'s words, and still shows every finding of code', async () => {
    const off = { ...board, agent: { state: 'off' as const, reason: 'The agent stage is switched off, so these are the findings of code alone.', saved: false } }
    vi.mocked(api.board).mockResolvedValue(off)
    show()
    const line = await screen.findByLabelText('The agents')
    expect(within(line).getByText('Agents off')).toBeTruthy()
    expect(line.textContent).toContain('The agent stage is switched off, so these are the findings of code alone.')
    expect(within(screen.getByRole('region', { name: 'London' })).getByText('Not looked into yet.')).toBeTruthy()
    for (const [state, word] of [['unavailable', 'Agents unavailable'], ['over_budget', 'Over budget'], ['ran', 'Agents ran']] as const) {
      cleanup()
      vi.mocked(api.board).mockResolvedValue({ ...board, agent: { state, reason: `Said ${state}.`, saved: false } })
      show()
      expect(within(await screen.findByLabelText('The agents')).getByText(word)).toBeTruthy()
    }
  })

  it('shows the borrow rows across the markets, with J.P. Morgan and Goldman Sachs as no verdict, and who decides what in the footer', async () => {
    show()
    const borrow = await screen.findByRole('region', { name: 'Borrow' })
    expect(within(borrow).getAllByText(/No limit set, no verdict\./)).toHaveLength(2)
    expect(borrow.textContent).toContain('approved 118,500,000 of requested 125,000,000')
    expect(borrow.textContent).toContain('requested 42,000,000, approved is empty')
    expect(screen.getByText('The AOMC analyst approves messages. The execution trader decides hold or trade, by name.')).toBeTruthy()
  })

  it('shows J.P. Morgan as a discrepancy, and Goldman Sachs as done, once the limit is set and the rule is built', async () => {
    vi.mocked(api.board).mockResolvedValue(real.board.outOfDate)
    show()
    const borrow = await screen.findByRole('region', { name: 'Borrow' })
    // The outcome starts with a capital letter, and a space parts it from the bank's name.
    expect(within(borrow).getByText('J.P. Morgan').parentElement!.textContent).toContain('J.P. Morgan Discrepancy approved')
    expect(within(borrow).getByText('Missing evidence')).toBeTruthy()
    expect(within(borrow).queryByText('Goldman Sachs')).toBeNull()
  })
})

describe('hold or trade', () => {
  it('is offered for a market that is not ready or ready, never for one that is not due yet or closed', async () => {
    show()
    await market('London')
    expect(screen.getAllByRole('button', { name: /^Hold / }).map((b) => b.textContent)).toEqual(['Hold London', 'Hold Xetra'])
    expect(screen.queryByRole('button', { name: 'Hold New York' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Hold Tokyo' })).toBeNull()
  })

  it('is offered for New York at 14:15, when it is not ready', async () => {
    vi.mocked(api.board).mockResolvedValue(real.board.at1415)
    show()
    await market('New York')
    expect(screen.getByRole('button', { name: 'Hold New York' })).toBeTruthy()
    expect(screen.getByRole('heading', { name: 'The board · 14:15' })).toBeTruthy()
  })

  it('asks for a name before it sends anything', async () => {
    show()
    await market('London')
    expect((screen.getByLabelText('Your name, for London') as HTMLInputElement).value).toBe('')
    fireEvent.click(screen.getByRole('button', { name: 'Hold London' }))
    expect(screen.getByText('Type your name. A decision always needs a person.')).toBeTruthy()
    expect(api.decideBoard).not.toHaveBeenCalled()
  })

  it('sends the decision under the name typed, and shows the board the server answers with, the time in the time of the story', async () => {
    vi.mocked(api.decideBoard).mockResolvedValue(real.board.decided)
    show()
    await market('London')
    fireEvent.change(screen.getByLabelText('Your name, for London'), { target: { value: 'Tom Baker' } })
    await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Hold London' })) })
    expect(api.decideBoard).toHaveBeenCalledWith({ market: 'XLON', decision: 'hold', by: 'Tom Baker' })
    const decided = await screen.findByRole('region', { name: 'Decisions' })
    expect(decided.textContent).toContain('Hold London, by Tom Baker, 07:55.')
    expect(decided.textContent).not.toMatch(/2026|Z\b/)
  })

  it('says only an Execution trader decides, in the server\'s own words, to another role, and offers no button', async () => {
    deskStore.set({ desk: real.desk.saved, me: real.desk.saved.people.find((p) => p.role === 'aomc_analyst')! })
    show()
    expect(await screen.findAllByText('Only Execution trader may decide hold or trade, and Ana Ruiz is saved as AOMC analyst.')).toHaveLength(2)
    expect(screen.queryByRole('button', { name: 'Hold London' })).toBeNull()
  })

  it('shows what the server says when it refuses a name that has the wrong role, and when a market has nothing to decide', async () => {
    vi.mocked(api.decideBoard).mockRejectedValueOnce(new ApiError(403, real.errors.roleHold.code, real.errors.roleHold.message))
    show()
    await market('London')
    fireEvent.change(screen.getByLabelText('Your name, for London'), { target: { value: 'Ana Ruiz' } })
    await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Trade London' })) })
    expect(await screen.findByText(real.errors.roleHold.message)).toBeTruthy()
    vi.mocked(api.decideBoard).mockRejectedValueOnce(new ApiError(409, real.errors.nothingToDecide.code, real.errors.nothingToDecide.message))
    fireEvent.change(screen.getByLabelText('Your name, for Xetra'), { target: { value: 'Tom Baker' } })
    await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Hold Xetra' })) })
    expect(await screen.findByText(real.errors.nothingToDecide.message)).toBeTruthy()
  })
})

describe('when there is no board', () => {
  it('says in desk words that the checks have not run, with no step number', async () => {
    vi.mocked(api.board).mockRejectedValueOnce(new ApiError(409, 'no_run', real.errors.noRun.message))
    show()
    await waitFor(() => expect(screen.getByText('The board is not available yet')).toBeTruthy())
    expect(screen.getByText('The checks have not run yet, so the board has nothing to show. Run them in chapter 1 and the board fills in.')).toBeTruthy()
  })

  it('says in desk words that the checks did not run to the end, and does not repeat the server\'s step number', async () => {
    vi.mocked(api.board).mockRejectedValueOnce(new ApiError(409, 'run_not_finished', 'The checks for practice have run to step 3, and the board needs step 6, where code lists what it found against each market. Run the checks to the end first.'))
    show()
    await waitFor(() => expect(screen.getByText('The board is not available yet')).toBeTruthy())
    expect(screen.getByText('The checks did not run to the end, so the board has nothing to show yet. Run them again in chapter 2 and the board fills in.')).toBeTruthy()
    expect(document.body.textContent).not.toMatch(/step \d/)
  })

  it('shows the server\'s own sentence for any other problem', async () => {
    vi.mocked(api.board).mockRejectedValueOnce(new ApiError(409, 'board_unreadable', 'config/blocking.json is missing, so the board cannot be made.'))
    show()
    expect(await screen.findByText('config/blocking.json is missing, so the board cannot be made.')).toBeTruthy()
  })
})

describe('when the day changes under the board', () => {
  it('asks for the board again when the files of the day change: the agents wrote, the saved run was loaded, a decision was made', async () => {
    show()
    await market('London')
    expect(api.board).toHaveBeenCalledTimes(1)
    act(() => liveStore.set({ connection: 'live', runs: { practice: { status: 'ready', data: { ...real.run.saved, version: 'a-new-version' }, error: null } }, agent: null }))
    await waitFor(() => expect(api.board).toHaveBeenCalledTimes(2))
  })
})

describe('who decided hold or trade', () => {
  it('says the name and the time of the story, never the clock of the machine: the board sends no role with a decision', async () => {
    vi.mocked(api.board).mockResolvedValue(real.board.decided)
    show()
    const decided = await screen.findByRole('region', { name: 'Decisions' })
    expect(decided.textContent).toContain('Hold London, by Tom Baker, 07:55.')
    expect(decided.textContent).not.toMatch(/2026/)
  })
})
