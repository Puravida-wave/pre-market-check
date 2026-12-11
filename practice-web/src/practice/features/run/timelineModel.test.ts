import { describe, expect, it } from 'vitest'
import type { Workflow } from '../../../shared/api/types'
import { failingCitations, makeRun, workflow } from '../../test/runState'
import { joinNatural } from '../../../shared/lib/format'
import { real } from '../../test/real'
import { buildTimeline, flagSummary, GROUPS } from './timelineModel'

const rows = (groups: ReturnType<typeof buildTimeline>) => groups.flatMap((g) => g.rows)
const byKey = (key: string, run = makeRun()) => rows(buildTimeline(run, workflow)).find((r) => r.key === key)!

describe('the step list of the system view', () => {
  it('has 16 rows under the three phases of the workflow, and what is remembered comes last', () => {
    const groups = buildTimeline(makeRun(), workflow)
    expect(groups.map((g) => g.title)).toEqual(['Code finds what is wrong', 'The AI explains, code checks the AI', 'People decide, code remembers'])
    expect(groups.map((g) => g.rows.length)).toEqual([6, 6, 4])
    expect(rows(groups).map((r) => r.n)).toEqual([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16])
    expect(groups.map((g) => g.rows.map((r) => r.n))).toEqual([[1, 2, 3, 4, 5, 6], [7, 8, 9, 10, 11, 12], [13, 14, 15, 16]])
    expect(rows(groups).at(-1)!.key).toBe('remember')
    expect(GROUPS.flatMap((g) => g.steps)).toHaveLength(16)
  })

  it('puts the drafts before the number check, the judges after it, and the approval and the hold or trade decision before the recheck', () => {
    expect(rows(buildTimeline(makeRun(), workflow)).slice(9).map((r) => [r.n, r.key])).toEqual([
      [10, 'drafts'], [11, 'cite'], [12, 'judge'], [13, 'approval'], [14, 'hold_or_trade'], [15, 'recheck'], [16, 'remember'],
    ])
  })

  it('takes the phase titles and their steps from the workflow the server sent', () => {
    const served: Workflow = { ...workflow, blocks: [{ id: 1, name: 'First', steps: [1, 2, 3, 4, 5, 6, 7, 8] }, { id: 2, name: 'Second', steps: [9, 10, 11, 12, 13, 14, 15, 16] }] }
    const groups = buildTimeline(makeRun(), served)
    expect(groups.map((g) => g.title)).toEqual(['First', 'Second'])
    expect(groups.map((g) => g.rows.length)).toEqual([8, 8])
    expect(buildTimeline(null, real.meta.workflow).map((g) => g.title)).toEqual(real.meta.workflow.blocks.map((b) => b.name))
  })

  it('keeps the three phases it was built with before the workflow has loaded, and when its phases do not name every step once', () => {
    const titles = ['Code finds what is wrong', 'The AI explains, code checks the AI', 'People decide, code remembers']
    expect(buildTimeline(makeRun(), null).map((g) => g.title)).toEqual(titles)
    expect(buildTimeline(makeRun(), { ...workflow, blocks: [] }).map((g) => g.title)).toEqual(titles)
    const missing: Workflow = { ...workflow, blocks: [{ id: 1, name: 'Only', steps: [1, 2, 3] }] }
    expect(buildTimeline(makeRun(), missing).map((g) => g.title)).toEqual(titles)
    const twice: Workflow = { ...workflow, blocks: [{ id: 1, name: 'A', steps: [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16] }, { id: 2, name: 'B', steps: [16] }] }
    expect(buildTimeline(makeRun(), twice).map((g) => g.title)).toEqual(titles)
    const unnamed = { ...workflow, blocks: [{ id: 1, steps: workflow.steps.map((s) => s.n) }] } as unknown as Workflow
    expect(buildTimeline(makeRun(), unnamed).map((g) => g.title)).toEqual(titles)
  })

  it('names each step in plain words, and keeps who does it', () => {
    expect(byKey('load')).toMatchObject({ title: 'Load the files', who: 'code' })
    expect(byKey('investigate')).toMatchObject({ title: 'Investigate what is open', who: 'agent' })
    expect(byKey('judge')).toMatchObject({ title: 'Mark the wording', who: 'agent' })
    expect(byKey('approval')).toMatchObject({ title: 'A person approves the words', who: 'person' })
    expect(byKey('hold_or_trade')).toMatchObject({ title: 'A person decides hold or trade', who: 'person' })
    expect(byKey('remember')).toMatchObject({ title: 'Remember what was decided', who: 'code' })
  })

  it('says what each step found, in desk words, from the run state', () => {
    expect(byKey('load').result).toBe('22 files loaded as they arrived')
    expect(byKey('checks').result).toBe('18 checks, 1 discrepancy and 1 missing evidence')
    expect(byKey('correlate').result).toBe('2 findings, each with its file and line')
    expect(byKey('cite').result).toBe('28 of 28 quotes match their files')
    expect(byKey('drafts').result).toBe('3 drafts, one per owner')
    expect(byKey('approval').result).toBe('1 of 3 decided')
    expect(byKey('classify').result).toBe('Code gave 3 items a state')
  })

  it('says what the judges, the hold or trade decision and the remembering found in the server\'s own sentence, and nothing before they have started', () => {
    const run = makeRun((n) => (n < 12 ? 'done' : n === 12 ? 'done' : n === 14 ? 'waiting' : n === 16 ? 'done' : 'idle'))
    expect(byKey('judge', run).result).toBe('server says judge')
    expect(byKey('hold_or_trade', run).result).toBe('server says hold_or_trade')
    expect(byKey('remember', run).result).toBe('server says remember')
    expect(byKey('recheck', run).result).toBe('')
    const idle = makeRun((n) => (n < 12 ? 'done' : 'idle'))
    expect(['judge', 'hold_or_trade', 'remember'].map((key) => byKey(key, idle).result)).toEqual(['', '', ''])
  })

  it('carries each status so a waiting or failed row can be highlighted', () => {
    expect(byKey('approval').status).toBe('waiting')
    expect(byKey('hold_or_trade', makeRun((n) => (n === 14 ? 'waiting' : 'done'))).status).toBe('waiting')
    const failed = makeRun((n) => (n < 11 ? 'done' : n === 11 ? 'failed' : 'idle'), { citation_check: failingCitations(['a', 'b']) })
    expect(byKey('cite', failed)).toMatchObject({ status: 'failed', result: '2 quotes do not match their files. Fix the findings and run the check again.' })
  })

  it('shows 16 steps that have not started, with nothing to say yet, when there is no run', () => {
    const none = rows(buildTimeline(null, workflow))
    expect(none).toHaveLength(16)
    expect(none.every((r) => r.status === 'idle' && r.result === '')).toBe(true)
    expect(none[0]!.title).toBe('Start the run')
  })

  it('falls back to the server sentence where the run does not hold the numbers', () => {
    const bare = makeRun(undefined, { checks: [], totals: null, findings: null, drafts: [] })
    expect(byKey('checks', bare).result).toBe('server says checks')
    expect(byKey('trigger', bare).result).toBe('server says trigger')
  })

  it('joins a list the way a person says it: no comma before the last "and"', () => {
    expect(joinNatural([])).toBe('')
    expect(joinNatural(['1 discrepancy'])).toBe('1 discrepancy')
    expect(joinNatural(['1 discrepancy', '2 missing evidence'])).toBe('1 discrepancy and 2 missing evidence')
    expect(joinNatural(['a', 'b', 'c'])).toBe('a, b and c')
  })

  it('joins the flagged states into one phrase, and says nothing when nothing is flagged', () => {
    expect(flagSummary(makeRun())).toBe('1 discrepancy and 1 missing evidence')
    expect(flagSummary(makeRun(undefined, { checks: [] }))).toBe('')
    expect(flagSummary(null)).toBe('')
  })
})

describe('the number check out of date, in the step list', () => {
  it('is its own status, with the sentence for its result, and not a failed step', () => {
    const row = byKey('cite', real.run.outOfDate)
    expect(row.status).toBe('out_of_date')
    expect(row.result).toBe(real.run.outOfDate.steps.find((s) => s.key === 'cite')!.summary)
    expect(rows(buildTimeline(real.run.outOfDate, workflow)).some((r) => r.status === 'failed')).toBe(false)
  })
})
