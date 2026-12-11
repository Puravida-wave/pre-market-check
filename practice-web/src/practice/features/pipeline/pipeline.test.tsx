import { cleanup, render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import type { ActivityEvent } from '../../../shared/api/types'
import { real } from '../../test/real'
import { makeRun, workflow } from '../../test/runState'
import { isBuiltIn } from './builds'
import { buildPipeline, type PipelineModel } from './model'
import { PipelineStrip } from './PipelineStrip'

afterEach(cleanup)

const blockedCall = (seq: number): ActivityEvent => ({
  seq, ts: `2026-11-23T09:00:0${seq}Z`, source: 'hook', actor: 'agent', kind: 'blocked', text: 'approve the draft', detail: 'That belongs to a person.', blocked: true, scenario: 'practice',
})
const model = (chapter: number, run = makeRun(), activity: ActivityEvent[] = [], scored = false) => buildPipeline(chapter, run, workflow, activity, scored)
const steps = (m: PipelineModel) => m.groups.flatMap((g) => g.steps)
const builtNames = (m: PipelineModel) => steps(m).filter((s) => s.built).map((s) => s.name)

const KEYS = [...workflow.steps.map((s) => s.key), 'guard', 'scoring']
const builtBy = (chapter: number) => KEYS.filter((key) => isBuiltIn(chapter, key)).sort()

describe('what each chapter builds in the pipeline', () => {
  it('maps the chapters to their steps, the guard and scoring', () => {
    expect([1, 2, 3, 4, 5, 6, 7, 8].map(builtBy)).toEqual([
      ['checks', 'findings', 'trigger'],
      ['context', 'load', 'recheck'],
      ['checks', 'classify'],
      ['chief', 'correlate', 'investigate'],
      ['guard'],
      ['approval', 'cite', 'drafts', 'judge'],
      ['recheck', 'scoring'],
      ['trigger'],
    ])
    expect(isBuiltIn(4, 'investigate')).toBe(true)
    expect(isBuiltIn(4, 'drafts')).toBe(false)
    expect(isBuiltIn(12, 'checks')).toBe(false)
  })

  it('has every step of the run but two, the guard and scoring built by some chapter, and nothing in a chapter that is not there', () => {
    const builtBySome = (key: string) => [1, 2, 3, 4, 5, 6, 7, 8].some((chapter) => isBuiltIn(chapter, key))
    expect(KEYS.filter((key) => !builtBySome(key))).toEqual(['hold_or_trade', 'remember'])   // no exercise of a chapter does these: a person does them on the board and in the files
    expect(KEYS).toHaveLength(18)
    expect(isBuiltIn(9, 'checks')).toBe(false)
    expect(isBuiltIn(1, 'unknown')).toBe(false)
  })

  it('lights the steps of each chapter on the strip and nothing else', () => {
    expect(builtNames(model(1))).toEqual(['Start', 'Checks', 'Evidence'])
    expect(builtNames(model(2))).toEqual(['Markets', 'Load', 'Recheck'])
    expect(builtNames(model(4))).toEqual(['Hand over', 'Investigate', 'Join'])
    expect(builtNames(model(6))).toEqual(['Numbers', 'Drafts', 'Judges', 'Approve'])
    expect(builtNames(model(8))).toEqual(['Start'])
    expect(model(5).guard.built).toBe(true)
    expect(builtNames(model(5))).toEqual([])
    expect(model(7).scoring.built).toBe(true)
    expect(model(1).guard.built).toBe(false)
    expect(model(1).scoring.built).toBe(false)
  })
})

describe('the pipeline model', () => {
  it('has the 16 steps in the three groups of Code, Claude and Person, with scoring after', () => {
    const m = model(1)
    expect(m.groups.map((g) => g.title)).toEqual(['Code', 'Claude', 'Person'])
    expect(m.groups.map((g) => g.steps.length)).toEqual([9, 5, 2])   // Numbers, Recheck and Remember are Code's: they sit under Code, not under Claude and Person
    expect(steps(m).map((s) => s.name)).toEqual(['Start', 'Markets', 'Load', 'Checks', 'States', 'Evidence', 'Numbers', 'Recheck', 'Remember', 'Hand over', 'Investigate', 'Join', 'Drafts', 'Judges', 'Approve', 'Hold or trade'])
    expect(m.groups.map((g) => g.steps.map((s) => s.name))).toEqual([
      ['Start', 'Markets', 'Load', 'Checks', 'States', 'Evidence', 'Numbers', 'Recheck', 'Remember'],
      ['Hand over', 'Investigate', 'Join', 'Drafts', 'Judges'],
      ['Approve', 'Hold or trade'],
    ])
    expect(m.scoring).toMatchObject({ name: 'Scoring', status: 'idle' })
  })

  it('takes the state of each step from the run, and says nothing is started without one', () => {
    const byName = (m: PipelineModel, name: string) => steps(m).find((s) => s.name === name)!
    const live = model(1)
    expect(byName(live, 'Checks').status).toBe('done')
    expect(byName(live, 'Approve').status).toBe('waiting')
    expect(byName(live, 'Recheck').status).toBe('idle')
    const deciding = model(1, makeRun((n) => (n === 14 ? 'waiting' : n < 14 ? 'done' : 'idle')))
    expect(byName(deciding, 'Hold or trade').status).toBe('waiting')
    expect(byName(deciding, 'Judges').status).toBe('done')
    expect(byName(deciding, 'Remember').status).toBe('idle')
    expect(steps(buildPipeline(1, null, workflow, [], false)).every((s) => s.status === 'idle')).toBe(true)
    const failing = model(1, makeRun((n) => (n === 8 ? 'failed' : n < 8 ? 'done' : 'idle')))
    expect(byName(failing, 'Investigate').status).toBe('failed')
    const running = model(1, makeRun((n) => (n === 8 ? 'active' : n < 8 ? 'done' : 'idle')))
    expect(byName(running, 'Investigate').status).toBe('active')
  })

  it('sends each step to the system view at that step, and the guard and scoring to their chapters', () => {
    const m = model(1)
    expect(steps(m).map((s) => s.href).sort()).toEqual(Array.from({ length: 16 }, (_, i) => `#/system/${i + 1}`).sort())
    expect(m.guard.href).toBe('#/5/2')
    expect(m.scoring.href).toBe('#/7/1')
  })

  it('counts the calls the guard has stopped', () => {
    expect(model(1).guard.detail).toBe('nothing stopped yet')
    expect(model(1, makeRun(), [blockedCall(1)]).guard.detail).toBe('1 call stopped')
    expect(model(1, makeRun(), [blockedCall(1), blockedCall(2)]).guard.detail).toBe('2 calls stopped')
  })

  it('marks scoring done only when the run is scored for real, and not just because a scorecard exists', () => {
    expect(model(7, makeRun(), [], true).scoring.status).toBe('done')
    expect(model(7, makeRun(), [], false).scoring.status).toBe('idle')
  })

  it('says to a screen reader what a step is, who does it, where it stands and whether the chapter builds it', () => {
    const m = model(6)
    const approve = steps(m).find((s) => s.name === 'Approve')!
    expect(approve.label).toBe('Approve. A person does this step. Waiting for a person. Built in this chapter.')
    expect(steps(m).find((s) => s.name === 'Hold or trade')!.label).toBe('Hold or trade. A person does this step. Not started.')
    const checks = steps(m).find((s) => s.name === 'Checks')!
    expect(checks.label).toBe('Checks. Code does this step. Done.')
    expect(steps(m).find((s) => s.name === 'Investigate')!.label).toContain('Claude does this step')
    expect(m.summary).toBe('The pipeline: 12 of 16 steps done. Built in this chapter: Numbers, Drafts, Judges, Approve.')
    expect(model(5).summary).toContain('Built in this chapter: the guard.')
  })
})

describe('the pipeline strip', () => {
  const show = (m: PipelineModel) => render(<PipelineStrip model={m} />)

  it('is a labelled list of every step, as links, with the legend and a summary for a screen reader', () => {
    show(model(4, makeRun(), [blockedCall(1)]))
    const nav = screen.getByRole('navigation', { name: 'The pipeline' })
    expect(within(nav).getByText('Built in this chapter')).toBeTruthy()
    expect(within(nav).getAllByRole('link')).toHaveLength(16 + 1 + 1)
    expect(within(nav).getAllByRole('list').length).toBeGreaterThan(3)
    expect(nav.querySelector('.sr-only')?.textContent).toContain('12 of 16 steps done')
    const investigate = within(nav).getByRole('link', { name: 'Investigate. Claude does this step. Done. Built in this chapter.' })
    expect(investigate.getAttribute('href')).toBe('#/system/8')
    expect(within(nav).getByRole('link', { name: /^The guard checks every action before it runs, 1 call stopped\.$/ }).getAttribute('href')).toBe('#/5/2')
    expect(within(nav).getByRole('link', { name: 'Scoring. Code does this step. Not started.' }).getAttribute('href')).toBe('#/7/1')
  })

  it('puts Code, Claude and Person in order, with the guard in the Claude group and scoring in a group after', () => {
    show(model(1))
    const groups = Array.from(document.querySelectorAll<HTMLElement>('li.pipe-group'))
    expect(groups.map((g) => g.dataset.group)).toEqual(['code', 'agent', 'person', 'scoring'])
    expect(within(groups[1]!).getByRole('link', { name: /^The guard/ })).toBeTruthy()
    expect(within(groups[0]!).queryByRole('link', { name: /^The guard/ })).toBeNull()
    expect(groups.map((g) => g.querySelector('.pipe-title')?.textContent)).toEqual(['Code', 'Claude', 'Person', 'After'])
  })

  it('lights the steps the chapter builds and leaves the others plain', () => {
    show(model(3))
    const lit = Array.from(document.querySelectorAll<HTMLElement>('a.pipe-step[data-built]')).map((a) => a.querySelector('.pipe-name')?.textContent)
    expect(lit).toEqual(['Checks', 'States'])
    expect(document.querySelectorAll('a.pipe-guard[data-built]')).toHaveLength(0)
    cleanup()
    show(model(5))
    expect(document.querySelectorAll('a.pipe-step[data-built]')).toHaveLength(0)
    expect(document.querySelectorAll('a.pipe-guard[data-built]')).toHaveLength(1)
    cleanup()
    show(model(7))
    expect(Array.from(document.querySelectorAll('a.pipe-step[data-built] .pipe-name')).map((n) => n.textContent)).toEqual(['Recheck', 'Scoring'])
  })

  it('shows where each step stands, in words only for the ones that need a look', () => {
    show(model(1, makeRun((n) => (n < 8 ? 'done' : n === 8 ? 'active' : n === 9 ? 'failed' : n === 13 || n === 14 ? 'waiting' : 'idle'))))
    const state = (name: string) => document.querySelector(`a.pipe-step[aria-label^="${name}."]`)?.querySelector('.pipe-state')?.textContent
    expect(state('Investigate')).toBe('Running')
    expect(state('Join')).toBe('Failed')
    expect(state('Approve')).toBe('Waiting')
    expect(state('Hold or trade')).toBe('Waiting')
    expect(state('Checks')).toBe('')
    expect(state('Recheck')).toBe('')
    expect(document.querySelector('a.pipe-step[aria-label^="Join."]')?.getAttribute('data-status')).toBe('failed')
  })
})

describe('the pipeline from the run the server sent', () => {
  it('says what each step checked about itself, in the words the server sends with it', () => {
    const m = buildPipeline(3, real.run.saved, real.meta.workflow, [], false)
    const cite = steps(m).find((s) => s.key === 'cite')!
    expect(cite.status).toBe('done')
    expect(cite.label).toContain('Checked: Every number matches its source.')
    const approval = steps(m).find((s) => s.key === 'approval')!
    expect(approval.label).not.toContain('Checked')   // nothing to read yet: no decision
  })

  it('says what the judges and the hold or trade decision checked about themselves, and that the decision waits for a person', () => {
    const m = buildPipeline(6, real.run.judged, real.meta.workflow, [], false)
    const judge = steps(m).find((s) => s.key === 'judge')!
    expect(judge).toMatchObject({ name: 'Judges', status: 'done' })
    expect(judge.label).toContain('Checked: Every draft has its marks, on the text as it is now.')
    const hold = steps(m).find((s) => s.key === 'hold_or_trade')!
    expect(hold).toMatchObject({ name: 'Hold or trade', who: 'person', status: 'waiting', href: '#/system/14' })
    expect(hold.label).toContain('Checked: Every decision names the market, hold or trade, a person and a time.')
    expect(hold.built).toBe(false)
  })

  it('shows the number check as out of date, in its own word and colour, and not as failed', () => {
    const m = buildPipeline(6, real.run.outOfDate, real.meta.workflow, [], false)
    const cite = steps(m).find((s) => s.key === 'cite')!
    expect(cite.status).toBe('out_of_date')
    expect(cite.label).toContain('Out of date.')
    expect(steps(m).some((s) => s.status === 'failed')).toBe(false)
    render(<PipelineStrip model={m} />)
    const link = document.querySelector('a.pipe-step[data-status="out_of_date"]')!
    expect(link.querySelector('.pipe-state')!.textContent).toBe('Out of date')
    expect(link.getAttribute('aria-label')).toMatch(/^Numbers\./)
  })
})
