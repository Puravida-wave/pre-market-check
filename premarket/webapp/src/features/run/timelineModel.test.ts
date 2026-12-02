import { describe, expect, it } from 'vitest'
import { failingCitations, makeRun, workflow } from '../../test/runState'
import { joinNatural } from '../../lib/format'
import { real } from '../../test/real'
import { buildTimeline, flagSummary, GROUPS } from './timelineModel'

const rows = (groups: ReturnType<typeof buildTimeline>) => groups.flatMap((g) => g.rows)
const byKey = (key: string, run = makeRun()) => rows(buildTimeline(run, workflow)).find((r) => r.key === key)!

describe('the step list of the system view', () => {
  it('has 13 rows under the three headings of the deck, and the recheck comes last', () => {
    const groups = buildTimeline(makeRun(), workflow)
    expect(groups.map((g) => g.title)).toEqual(['Code calculates', 'The agents investigate', 'A person decides'])
    expect(groups.map((g) => g.rows.length)).toEqual([6, 5, 2])
    expect(rows(groups).map((r) => r.n)).toEqual([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13])
    expect(rows(groups).at(-1)!.key).toBe('recheck')
    expect(GROUPS.flatMap((g) => g.steps)).toHaveLength(13)
  })

  it('names each step in plain words, and keeps who does it', () => {
    expect(byKey('load')).toMatchObject({ title: 'Load the files', who: 'code' })
    expect(byKey('investigate')).toMatchObject({ title: 'Investigate what is open', who: 'agent' })
    expect(byKey('approval')).toMatchObject({ title: 'A person decides', who: 'person' })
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

  it('carries each status so a waiting or failed row can be highlighted', () => {
    expect(byKey('approval').status).toBe('waiting')
    const failed = makeRun((n) => (n < 10 ? 'done' : n === 10 ? 'failed' : 'idle'), { citation_check: failingCitations(['a', 'b']) })
    expect(byKey('cite', failed)).toMatchObject({ status: 'failed', result: '2 quotes do not match their files. Fix the findings and run the check again.' })
  })

  it('shows 13 steps that have not started, with nothing to say yet, when there is no run', () => {
    const none = rows(buildTimeline(null, workflow))
    expect(none).toHaveLength(13)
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
