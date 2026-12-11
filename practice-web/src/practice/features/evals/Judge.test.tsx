import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import type { RunState } from '../../../shared/api/types'
import { real } from '../../test/real'
import { makeJudge, makeRun } from '../../test/runState'
import { JudgeReport } from '../../../shared/components/JudgeReport'

afterEach(() => cleanup())

const judged = (patch: Partial<RunState> = {}) => makeRun(undefined, { judge: makeJudge(), ...patch })
const show = (run: RunState = judged()) => render(<JudgeReport judge={run.judge!} drafts={run.drafts} />)

/** The cell where one question meets one draft. */
function cell(question: string, draft: string): HTMLElement {
  const table = screen.getByRole('table')
  const at = within(table).getAllByRole('columnheader').findIndex((h) => h.textContent?.startsWith(draft))
  const row = within(table).getByRole('rowheader', { name: question }).closest('tr') as HTMLElement
  return within(row).getAllByRole('cell')[at - 1]!
}

describe('the AI judge report', () => {
  it('puts the questions down the side and the drafts across the top, with a mark in each cell', () => {
    show()
    const table = screen.getByRole('table')
    expect(within(table).getAllByRole('columnheader').slice(1).map((h) => h.textContent)).toEqual(['Financing.md', 'Ops.md'])
    expect(within(table).getAllByRole('rowheader').map((h) => h.textContent)).toEqual(['Is the subject line actionable?', 'Are the facts cited?', 'Is there a clear ask?', 'Is a recheck time stated?'])
    expect(within(cell('Is the subject line actionable?', 'Financing.md')).getByRole('button').getAttribute('data-v')).toBe('pass')
    expect(within(cell('Is a recheck time stated?', 'Financing.md')).getByRole('button').getAttribute('data-v')).toBe('fail')
    expect(within(cell('Is there a clear ask?', 'Financing.md')).getByRole('button').getAttribute('data-v')).toBe('split')
    expect(within(cell('Is a recheck time stated?', 'Ops.md')).getByRole('button').getAttribute('data-v')).toBe('pass')
    // Every mark is a word as well as a colour.
    expect(cell('Is a recheck time stated?', 'Financing.md').textContent).toContain('Fail')
  })

  it('shows the votes when the runs did not all agree, and nothing when they did', () => {
    show()
    expect(within(cell('Are the facts cited?', 'Financing.md')).getByText('2 of 3')).toBeTruthy()
    expect(within(cell('Is there a clear ask?', 'Financing.md')).getByText('1 pass, 1 fail')).toBeTruthy()
    expect(cell('Is the subject line actionable?', 'Financing.md').querySelector('.jv-votes')).toBeNull()
    expect(cell('Is a recheck time stated?', 'Financing.md').querySelector('.jv-votes')).toBeNull()
  })

  it('opens the reason and the quote of a cell, and closes them again', () => {
    show()
    const fail = within(cell('Is a recheck time stated?', 'Financing.md')).getByRole('button')
    expect(fail.getAttribute('aria-expanded')).toBe('false')
    expect(screen.queryByText('No time is given for a recheck.')).toBeNull()
    fireEvent.click(fail)
    const why = screen.getByRole('region', { name: 'Why: Financing.md, Is a recheck time stated?' })
    expect(why.textContent).toContain('No time is given for a recheck.')
    expect(why.textContent).toContain('"We will look again"')
    expect(why.textContent).toContain('votes: 0 pass, 3 fail')
    expect(fail.getAttribute('aria-expanded')).toBe('true')
    fireEvent.click(within(cell('Is there a clear ask?', 'Financing.md')).getByRole('button'))
    expect(screen.getAllByRole('region', { name: /^Why:/ })).toHaveLength(1)
    expect(screen.getByRole('region', { name: /^Why:/ }).textContent).toContain('The ask is there but not to one named person.')
    fireEvent.click(within(cell('Is there a clear ask?', 'Financing.md')).getByRole('button'))
    expect(screen.queryByRole('region', { name: /^Why:/ })).toBeNull()
  })

  it('lists a draft that could not be graded apart, with the class and the message, and never counts it as a fail', () => {
    show()
    const box = screen.getByText('Could not grade').closest('.sheet') as HTMLElement
    expect(box.textContent).toContain('Risk.md')
    expect(box.textContent).toBe('Could not gradeRisk.md (run 2) RateLimitError: Too many requests. Try again in a minute.')
    expect(within(screen.getByRole('table')).queryByText('Risk.md')).toBeNull()
    // The one fail in the grid is Financing.md's. The draft that errored adds none.
    expect(within(screen.getByRole('table')).getAllByRole('button').filter((b) => b.getAttribute('data-v') === 'fail')).toHaveLength(1)
    expect(screen.getByText(/1 of 2/, { selector: 'b' }).closest('p')!.textContent).toBe('1 of 2 graded drafts passed every question. 1 could not be graded.')
  })

  it('says so when no draft could be graded, and shows no grid', () => {
    const only = makeJudge().drafts[2]!
    show(judged({ judge: makeJudge({ drafts: [only] }) }))
    expect(screen.getByText('No draft could be graded.')).toBeTruthy()
    expect(screen.queryByRole('table')).toBeNull()
    expect(screen.getByText('Could not grade')).toBeTruthy()
  })

  it('marks a not graded cell with a tag, not with a fail', () => {
    const judge = makeJudge()
    judge.drafts[1]!.results = judge.drafts[1]!.results.filter((r) => r.id !== 'ask')
    show(judged({ judge }))
    expect(within(cell('Is there a clear ask?', 'Ops.md')).getByText('not graded')).toBeTruthy()
    expect(within(cell('Is there a clear ask?', 'Ops.md')).queryByRole('button')).toBeNull()
  })

  it('tells a draft whose text changed since it was graded', () => {
    const run = judged()
    run.drafts[1] = { ...run.drafts[1]!, sha256: 'new' }
    show(run)
    const heads = within(screen.getByRole('table')).getAllByRole('columnheader')
    expect(heads.find((h) => h.textContent?.startsWith('Ops.md'))!.textContent).toContain('earlier version')
    expect(heads.find((h) => h.textContent?.startsWith('Financing.md'))!.textContent).not.toContain('earlier version')
  })

  it('shows the model, the runs, the requests and the tokens, and no effort and no time of the machine', () => {
    show()
    expect(screen.getByText('Model claude-opus-5-5 · 3 runs for each draft · 9 requests · 12,400 tokens in, 1,830 out')).toBeTruthy()
    expect(document.body.textContent).not.toMatch(/effort|judged at|2026-/)
  })

  it('reads the judge\'s answer as the server sent it, the marks beside each draft included', () => {
    const run = { ...real.run.judged }
    show(run)
    const heads = within(screen.getByRole('table')).getAllByRole('columnheader').map((h) => h.textContent)
    expect(heads.some((h) => h?.startsWith('Broker.md'))).toBe(true)
    expect(screen.getByText(/^Model claude-opus-5-5/).textContent).toMatch(/2 runs for each draft/)
  })
})

describe('how far the judge can be trusted', () => {
  it('warns that it is not calibrated yet, and how many drafts people have labelled', () => {
    show()
    const note = screen.getByText('Not calibrated yet: advisory only.').closest('.notice') as HTMLElement
    expect(note.classList.contains('warn')).toBe(true)
    expect(note.textContent).toContain("A person labels drafts, then the judge's grades are compared with theirs.")
    expect(note.textContent).toContain('2 drafts labelled so far.')
  })

  it('says how often it agrees with people once it is calibrated', () => {
    show(judged({ judge: makeJudge({ calibration: { status: 'calibrated', overall_agreement: 0.917, labelled_drafts: 24, checked_at: '2026-11-22T10:00:00Z' } }) }))
    const note = screen.getByText('Agrees with people on 92% of labelled grades.').closest('.notice') as HTMLElement
    expect(note.classList.contains('ok')).toBe(true)
    expect(note.textContent).toContain('24 drafts labelled so far.')
    expect(screen.queryByText('Not calibrated yet: advisory only.')).toBeNull()
  })

  it('warns, with the agreement, when it agrees too rarely', () => {
    show(judged({ judge: makeJudge({ calibration: { status: 'below_threshold', overall_agreement: 0.62, labelled_drafts: 12, checked_at: '2026-11-22T10:00:00Z', reason: 'The facts question agrees on 40%.' } }) }))
    const note = screen.getByText('Not trusted yet: agrees with people on 62% of labelled grades.').closest('.notice') as HTMLElement
    expect(note.classList.contains('warn')).toBe(true)
    expect(note.textContent).toContain('Advisory only.')
    expect(note.textContent).toContain('The facts question agrees on 40%.')
  })
})
