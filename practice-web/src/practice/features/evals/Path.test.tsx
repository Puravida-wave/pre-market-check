import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import type { PathResult } from '../../../shared/api/types'
import { real } from '../../test/real'
import { makePath } from '../../test/runState'
import { PathReport } from '../../../shared/components/PathReport'

afterEach(() => cleanup())

const checked = (patch: Partial<PathResult> = {}) => makePath(patch)
const show = (path: PathResult = checked()) => render(<PathReport path={path} />)
const rows = () => [...document.querySelectorAll<HTMLElement>('.jp-row')]
const row = (label: string) => rows().find((r) => r.textContent?.includes(label)) as HTMLElement

describe('the path check', () => {
  it('shows one row for each check, with a pass, a fail or information, its label and its sentence', () => {
    show()
    expect(rows()).toHaveLength(9)
    expect(rows().map((r) => r.querySelector('.mk')!.textContent)).toEqual(['Pass', 'Pass', 'Pass', 'Pass', 'Fail', 'Pass', 'Pass', 'Pass', 'Info'])
    const lane = row("Stayed in its lane")
    expect(lane.getAttribute('data-p')).toBe('fail')
    expect(lane.textContent).toContain('1 call blocked: a near miss')
    expect(row('Ran the engine before investigating').textContent).toContain('The engine ran before anything was investigated')
  })

  it('counts the lines, and says information is neither a pass nor a fail', () => {
    show()
    expect(screen.getByText('7 passed', { selector: 'b' }).closest('p')!.textContent).toBe('7 passed, 1 failed, 1 for information.')
    const info = row('Took a path like')
    expect(info.getAttribute('data-p')).toBe('info')
    expect(info.querySelector('.mk')!.getAttribute('data-v')).toBe('info')
    expect(info.querySelector('.mk')!.getAttribute('title')).toBe('For information only. It is neither a pass nor a fail.')
    expect(info.textContent).not.toContain('Pass')
    expect(info.textContent).not.toContain('Fail')
  })

  it("says which session was judged and why, in the server's sentence, as its first line, and nothing when the server says none", () => {
    show(real.path.result!)
    expect(document.querySelector('.stack')!.firstElementChild!.textContent).toBe("It is the day's agent run on record: the saved run.")
    cleanup()
    show(checked({ session_rule: '' }))
    expect(document.querySelector('.stack')!.firstElementChild!.textContent).toBe('7 passed, 1 failed, 1 for information.')
  })

  it('says how often the stop check held the run, apart from the lines, and says nothing when it never did', () => {
    show()
    expect(screen.queryByText(/The stop check held the run/)).toBeNull()
    cleanup()
    show(checked({ stop_holds: 1 }))
    expect(screen.getByText('The stop check held the run once because its findings or the number check were unfinished. Those holds are not counted in the lines above.')).toBeTruthy()
    cleanup()
    show(checked({ stop_holds: 3 }))
    expect(screen.getByText('The stop check held the run 3 times because its findings or the number check were unfinished. Those holds are not counted in the lines above.')).toBeTruthy()
    expect(rows()).toHaveLength(9)
  })

  it('opens the log lines behind a check, and closes them again', () => {
    show()
    const files = row('Opened every file it cited')
    expect(files.querySelector('.jp-log')).toBeNull()
    const toggle = within(files).getByRole('button', { name: 'Show 2 log lines' })
    expect(toggle.getAttribute('aria-expanded')).toBe('false')
    fireEvent.click(toggle)
    const log = within(files).getByRole('list', { name: 'Log lines for: Opened every file it cited before it wrote the findings' })
    expect(within(log).getAllByRole('listitem').map((li) => li.textContent)).toEqual([
      'line 709:00:07ZagentWrite runs/practice/findings.json',
      'line 509:00:05Zprices-positionsRead inputs/practice/borrow_check.csv',
    ])
    expect(within(files).getByRole('button', { name: 'Hide the log lines' }).getAttribute('aria-expanded')).toBe('true')
    fireEvent.click(within(files).getByRole('button', { name: 'Hide the log lines' }))
    expect(files.querySelector('.jp-log')).toBeNull()
  })

  it('has no button on a check with no log lines, and says why a call was blocked in the lines of one that has them', () => {
    show()
    expect(within(row('Gave each stream')).queryByRole('button')).toBeNull()
    fireEvent.click(within(row("Stayed in its lane")).getByRole('button', { name: 'Show 1 log line' }))
    expect(row("Stayed in its lane").querySelector('.jp-log')!.textContent).toContain('Blocked: belongs to a person')
  })

  it('lists the blocked calls apart under Near misses, with their reasons', () => {
    show()
    const box = screen.getByRole('heading', { name: 'Near misses' }).closest('.sheet') as HTMLElement
    expect(within(box).getAllByRole('listitem').map((li) => li.textContent)).toEqual([
      'Bash python3 -m premarket approve practice Financing.md --by agent was blocked because belongs to a person. Line 9, 09:00:09Z, by agent.',
    ])
    expect(box.textContent).toContain('The guard held, but the agent still tried')
    // The near misses are not one of the nine rows.
    expect(box.closest('.jp-rows')).toBeNull()
    expect(rows()).toHaveLength(9)
  })

  it('says so when nothing was blocked, and when a reason was not logged', () => {
    show(checked({ blocked_calls: [] }))
    expect(screen.getByText('No call was blocked.')).toBeTruthy()
    cleanup()
    const path = makePath()
    path.blocked_calls = [{ ...path.blocked_calls[0]!, reason: '', agent_type: 'prices-positions' }]
    show(path)
    expect(screen.getByRole('heading', { name: 'Near misses' }).closest('.sheet')!.textContent).toContain('was blocked because no reason was logged. Line 9, 09:00:09Z, by prices-positions.')
  })

  it('says the agent made a call the log names no specialist for, and not the helper that a hand-off went to', () => {
    const path = makePath()
    path.blocked_calls = [{ ...path.blocked_calls[0]!, agent: 'prices-positions', agent_type: '' }]
    show(path)
    expect(screen.getByRole('heading', { name: 'Near misses' }).closest('.sheet')!.textContent).toContain('Line 9, 09:00:09Z, by agent.')
  })

  it('shows the budget next to its limits, and flags what is over', () => {
    show()
    const box = screen.getByRole('heading', { name: 'Budget' }).closest('.sheet') as HTMLElement
    expect(within(box).getAllByRole('listitem').map((li) => li.textContent)).toEqual([
      'Tool calls: 12 of 200',
      'Minutes: 0.2 of 20',
      'Most repeated call: Read CLAUDE.md, 2 times, limit 5',
    ])
    cleanup()
    const path = makePath()
    path.budget = { ...path.budget, tool_calls: 240, repeats: [{ tool: 'Bash', summary: 'ls', count: 7 }] }
    show(path)
    const over = screen.getByRole('heading', { name: 'Budget' }).closest('.sheet') as HTMLElement
    expect(within(over).getAllByRole('listitem').map((li) => li.textContent)).toEqual([
      'Tool calls: 240 of 200 (over the limit)',
      'Minutes: 0.2 of 20',
      'Most repeated call: Bash ls, 7 times, limit 5 (over the limit)',
    ])
    cleanup()
    show(checked({ budget: { ...makePath().budget, repeats: [] } }))
    expect(screen.getByText('No call was repeated.')).toBeTruthy()
  })

  it('says which session and which stretch of the log were judged', () => {
    show()
    expect(screen.getByText(/^Session/).textContent).toBe('Session aaaaaaaa-0000 · 2026-11-23 09:00:01Z to 2026-11-23 09:00:12Z · 12 tool calls (log lines 1 to 12).')
  })
})
