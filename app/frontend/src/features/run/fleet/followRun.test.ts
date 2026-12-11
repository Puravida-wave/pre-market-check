import { describe, expect, it } from 'vitest'
import type { LogRow } from '../../../api/logs'
import { aRow, aRun } from '../../../test/logRows'
import { outcomeWords } from '../../../components/runOutcome'
import { endedWords, runOnShow, standingWords } from './followRun'

const BASE = aRun()

/** A run of the agents that started and, unless it is still going, ended. */
const run = (started_at: string, finished_at: string | null) => aRun({ started_at, finished_at })

const call = (n: number, at: string | null, source: LogRow['source'] = 'calls'): LogRow => aRow({ n, at, source, text: `Row ${n}` })
const numbersOf = (rows: LogRow[]): number[] => rows.map((one) => one.n)

describe('the rows of the run on show: the calls and the runs of the agents, from the run that is on or the one that was last', () => {
  const TIMELINE = [
    call(1, '2026-12-01T07:00:00Z', 'checks'),
    call(2, '2026-12-01T07:46:00Z', 'agents'),
    call(3, '2026-12-01T07:47:00Z'),
    call(4, '2026-12-01T07:48:00Z', 'desk'),
    call(5, '2026-12-01T08:10:00Z'),
    call(6, '2026-12-01T08:11:00Z'),
  ]
  const FIRST = run('2026-12-01T07:46:00Z', '2026-12-01T07:48:30Z')

  it('shows every call and run of the day when the agents work and none has a record: whatever began the work is in them', () => {
    expect(numbersOf(runOnShow(TIMELINE, [], true).rows)).toEqual([2, 3, 5, 6])
    expect(runOnShow(TIMELINE, [], true).ended).toBeNull()
  })

  it('shows only what came after the last run ended when the agents work again', () => {
    const shown = runOnShow(TIMELINE, [FIRST], true)
    expect(numbersOf(shown.rows)).toEqual([5, 6])
    expect(shown.ended).toBeNull()
  })

  it('takes a record that has no end for the run that is on, and shows its rows from the run before it', () => {
    const shown = runOnShow(TIMELINE, [FIRST, run('2026-12-01T08:09:00Z', null)], true)
    expect(numbersOf(shown.rows)).toEqual([5, 6])
    expect(shown.ended).toBeNull()
  })

  it('keeps the rows of the last run when it has ended, up to its end, and says which run it was', () => {
    const shown = runOnShow(TIMELINE, [FIRST], false)
    expect(numbersOf(shown.rows)).toEqual([2, 3])
    expect(shown.ended).toBe(FIRST)
  })

  it('shows only the last of two runs: the rows after the first ended, up to the end of the second', () => {
    const second = run('2026-12-01T08:09:00Z', '2026-12-01T08:10:30Z')
    const shown = runOnShow(TIMELINE, [FIRST, second], false)
    expect(numbersOf(shown.rows)).toEqual([5])
    expect(shown.ended).toBe(second)
  })

  it('shows the rows from the run before when the last record has no end and nothing works', () => {
    const cut = run('2026-12-01T08:09:00Z', null)
    const shown = runOnShow(TIMELINE, [FIRST, cut], false)
    expect(numbersOf(shown.rows)).toEqual([5, 6])
    expect(shown.ended).toBe(cut)
  })

  it('has no run to say and shows every call when nothing works and nothing was recorded', () => {
    expect(runOnShow(TIMELINE, [], false)).toEqual({ rows: [TIMELINE[1], TIMELINE[2], TIMELINE[4], TIMELINE[5]], ended: null })
  })

  it('never leaves out a row that has no time, or a time it cannot read: it cannot be put outside the run', () => {
    const timeline = [call(1, null), call(2, 'sometime'), call(3, '2026-12-01T07:00:00Z'), call(4, '2026-12-01T08:10:00Z')]
    expect(numbersOf(runOnShow(timeline, [FIRST], true).rows)).toEqual([1, 2, 4])
  })

  it('has no bound for a run that recorded no time: its rows stay, and so do those of the run after it', () => {
    const unrecorded = aRun({ started_at: null, finished_at: null })
    expect(numbersOf(runOnShow(TIMELINE, [unrecorded], true).rows)).toEqual([2, 3, 5, 6])
    expect(numbersOf(runOnShow(TIMELINE, [unrecorded, run('2026-12-01T08:09:00Z', null)], true).rows)).toEqual([2, 3, 5, 6])
  })

  it('keeps the rows in the order the server gave them: the page sorts nothing', () => {
    expect(numbersOf(runOnShow([...TIMELINE].reverse(), [FIRST], true).rows)).toEqual([6, 5])
  })
})

describe('how a run ended, in the record\'s own words', () => {
  it('says the outcome the record holds, and that it was not recorded when it holds none: never a blank', () => {
    const outcomes = [run('2026-12-01T08:00:00Z', null), { ...BASE, outcome: null }, { ...BASE, outcome: '' }]
    expect(outcomes.map(outcomeWords)).toEqual(['done', 'not recorded', 'not recorded'])
  })

  it('says the outcome, then the record\'s note when it has one', () => {
    expect(endedWords({ ...BASE, outcome: 'stopped', note: 'A person stopped it.' })).toBe('How it ended: stopped. A person stopped it.')
    expect(endedWords({ ...BASE, outcome: 'done', note: '' })).toBe('How it ended: done.')
    expect(endedWords({ ...BASE, outcome: 'failed', note: null })).toBe('How it ended: failed.')
  })

  it('says that how it ended is not recorded when there is no record', () => {
    expect(endedWords(null)).toBe('How it ended: not recorded.')
  })
})

describe('the one line over the rows of the run on show', () => {
  const ROWS = [call(1, '2026-12-01T08:10:00Z')]

  it('says no call has been made yet while the agents work and the run has no row, and nothing while it has', () => {
    expect([standingWords([], null, true), standingWords(ROWS, null, true)]).toEqual(['The agents have made no call in this run yet.', null])
  })

  it('says the agents have not run when nothing works, nothing was recorded and no call was made', () => {
    expect(standingWords([], null, false)).toBe('The agents have not run for this day.')
  })

  it('says how the last run ended once nothing works, whether or not it has rows, and that it is not recorded when there is no record', () => {
    expect(standingWords(ROWS, BASE, false)).toBe('How it ended: done.')
    expect(standingWords([], BASE, false)).toBe('How it ended: done.')
    expect(standingWords(ROWS, null, false)).toBe('How it ended: not recorded.')
  })
})
