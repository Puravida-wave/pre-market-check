import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { BudgetSample } from './Budget.sample'
import { EarlierRunsSample } from './EarlierRuns.sample'
import { FieldSample } from './Field.sample'
import { FormNoteSample } from './FormNote.sample'
import { JudgeNoteSample } from './JudgeNote.sample'
import { JudgeReportSample } from './JudgeReport.sample'
import { MarkSample } from './Mark.sample'
import { NameFieldSample } from './NameField.sample'
import { NearMissesSample } from './NearMisses.sample'
import { NextRunsSample } from './NextRuns.sample'
import { PathCountsSample } from './PathCounts.sample'
import { PathReportSample } from './PathReport.sample'
import { PathRowSample } from './PathRow.sample'
import { SessionLineSample } from './SessionLine.sample'
import { SessionRuleSample } from './SessionRule.sample'
import { StopHoldsSample } from './StopHolds.sample'

afterEach(cleanup)

describe('every sample of a shared component of the desk draws, so a person who copies it starts from something that works', () => {
  it('a field has a label, and the label names the input', () => {
    render(<FieldSample />)
    expect(screen.getByLabelText('Heartbeat limit, in minutes')).toHaveProperty('value', '0.5')
  })

  it('a name field is marked invalid while it is empty, and not when a name is typed', () => {
    render(<NameFieldSample />)
    const input = screen.getByLabelText('Your name')
    expect(input.getAttribute('aria-invalid')).toBe('true')
    fireEvent.change(input, { target: { value: 'Ana Silva' } })
    expect(input.getAttribute('aria-invalid')).toBe('false')
  })

  it('a form note says that it worked, or why not, each in its own words', () => {
    render(<FormNoteSample />)
    expect(screen.getByText('Saved under Ana Silva.')).toBeTruthy()
    expect(screen.getByText('Write the note first.')).toBeTruthy()
  })

  it('the next runs name the job and the moment, from the schedule or from the time of the run', () => {
    render(<NextRunsSample />)
    const rows = screen.getAllByRole('listitem').map((row) => row.textContent)
    expect(rows).toEqual(['Pre-market run Wed 9 Dec 07:00 UTC', 'Close check 17:00'])
  })

  it('the earlier runs are numbered, and say when a run did not name its time', () => {
    render(<EarlierRunsSample />)
    const rows = screen.getAllByRole('listitem').map((row) => row.textContent)
    expect(rows).toEqual(['Run 2, judged at 07:45', 'Run 1, judged at each market’s own time'])
  })

  it('a mark is a word with a shape: pass, fail, and information that is neither', () => {
    render(<MarkSample />)
    for (const word of ['Pass', 'Fail', 'Info']) expect(screen.getByText(word)).toBeTruthy()
  })

  it('the judge’s note names the question that failed, says why, and says it is only a hint', () => {
    render(<JudgeNoteSample />)
    expect(screen.getByText('The judge flagged:')).toBeTruthy()
    expect(screen.getByText('Is the owner the one in the routing table?')).toBeTruthy()
    expect(screen.getByText('Not calibrated, so treat this as a hint.')).toBeTruthy()
  })

  it('the judge’s report is a grid of questions against drafts, with how far the judge can be trusted', () => {
    render(<JudgeReportSample />)
    const grid = screen.getByRole('table')
    expect(within(grid).getByRole('columnheader', { name: 'london' })).toBeTruthy()
    expect(within(grid).getByRole('rowheader', { name: 'Does each fact name its source?' })).toBeTruthy()
    expect(screen.getByText('Not calibrated yet: advisory only.')).toBeTruthy()
  })
})

describe('every sample of the path report draws one part of it, and the report draws them all', () => {
  it('a check of the path has its label and its detail, and the log lines stay behind a button', () => {
    render(<PathRowSample />)
    expect(screen.getByText('The engine ran first')).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Show 1 log line' })).toBeTruthy()
    expect(screen.queryByRole('list', { name: /Log lines for/ })).toBeNull()
  })

  it('the near misses say what was blocked, why, and who made the call', () => {
    render(<NearMissesSample />)
    expect(screen.getByText(/was blocked because approve is for a person\./)).toBeTruthy()
    expect(screen.getByText('Line 12, 07:46:10Z, by agent.')).toBeTruthy()
  })

  it('the budget says what was spent of what was allowed, and the most repeated call', () => {
    render(<BudgetSample />)
    expect(screen.getByText(/Tool calls:/).textContent).toBe('Tool calls: 14 of 60')
    expect(screen.getByText(/Most repeated call:/).textContent).toContain('Read inputs/practice/feed.csv, 2 times, limit 3')
  })

  it('the session rule, the counts, the session line and the stop holds each say their one thing', () => {
    render(<><SessionRuleSample /><PathCountsSample /><SessionLineSample /><StopHoldsSample /></>)
    expect(screen.getByText('The latest session that ran the engine for this day.')).toBeTruthy()
    expect(screen.getByText('1 passed')).toBeTruthy()
    expect(screen.getByText(/log lines 1 to 14/)).toBeTruthy()
    expect(screen.getByText(/The stop check held the run 2 times/)).toBeTruthy()
  })

  it('the report holds the checks, the near misses and the budget in one page', () => {
    render(<PathReportSample />)
    expect(screen.getAllByRole('listitem').length).toBeGreaterThan(2)
    expect(screen.getByRole('heading', { name: 'Near misses' })).toBeTruthy()
    expect(screen.getByRole('heading', { name: 'Budget' })).toBeTruthy()
  })
})
