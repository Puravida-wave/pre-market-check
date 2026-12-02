import { describe, expect, it } from 'vitest'
import type { StepStatus } from '../../../api/types'
import { real } from '../../../test/real'
import { makeRun, workflow } from '../../../test/runState'
import { buildFlowModel } from './model'

const tagsOf = (nodes: { tag: string }[]) => nodes.map((n) => n.tag)

describe('the run as a flow', () => {
  const model = buildFlowModel(makeRun(), workflow, 22)

  it('puts Code first, then the lead agent at step 7 after the findings, then the person, as slide 06 does', () => {
    expect(model.code.map((n) => n.step)).toEqual([1, 2, 3, 4, 5, 6])
    expect(model.lead).toMatchObject({ step: 7, title: "Hand the evidence to Claude's lead agent" })
    expect(model.person.map((n) => n.step)).toEqual([12, 13])
  })

  it('names the four read-only specialists, in place of one investigate node, all of step 8', () => {
    expect(model.helpers.map((n) => n.title)).toEqual(['Systems and connectivity', 'Prices and positions', 'Risk and changes', 'Forecasts and alphas'])
    expect(model.helpers.every((n) => n.step === 8 && n.who === 'agent' && n.method === 'read-only: Read, Grep, Glob')).toBe(true)
  })

  it('puts the judge between the drafts and the person, as its own node that is not a step of the run', () => {
    const titles = model.agents.map((n) => n.title)
    expect(model.agents.map((n) => n.id)).toEqual(['correlate', 'cite', 'drafts', 'judge'])
    expect(titles.at(-1)).toBe('Mark the wording')
    expect(model.agents.at(-1)).toMatchObject({ step: null, tag: 'Agent · Judge', method: 'rubric scoring' })
  })

  it('tags every node in the form who · component, with one set of tags', () => {
    expect(tagsOf(model.code)).toEqual(['Code · Scheduler', 'Code · Calendar', 'Code · Validation', 'Code · Rule checks', 'Code · Classifier', 'Code · Evidence'])
    expect(model.lead!.tag).toBe('Agent · Orchestrator')
    expect(tagsOf(model.helpers)).toEqual(Array(4).fill('Agent · Subagent'))
    expect(tagsOf(model.agents)).toEqual(['Code + Agent · Join', 'Code · Verifier', 'Agent · Drafter', 'Agent · Judge'])
    expect(tagsOf(model.person)).toEqual(['Person · Approver', 'Code · Re-run'])
  })

  it('shows the code method under each node', () => {
    expect(model.code.map((n) => n.method)).toEqual(['cron scheduler', 'calendar lookup', 'typed schema', 'pure functions', 'ordered rules', 'JSON records'])
    expect([model.lead!, ...model.agents, ...model.person].map((n) => n.method)).toEqual(['Agent SDK', 'key join', 're-read source', 'routing table', 'rubric scoring', 'approval queue', 'fingerprint diff'])
  })

  it('draws the number check and the recheck as Code, in the grey of Code', () => {
    expect(model.agents.find((n) => n.id === 'cite')!.who).toBe('code')
    expect(model.person.find((n) => n.id === 'recheck')!.who).toBe('code')
  })
})

describe('what a node says about itself', () => {
  it('shows what each step found, from the run', () => {
    const m = buildFlowModel(makeRun(), workflow, 22)
    expect(m.code.map((n) => n.sub)).toEqual(['auto-phase run', '2 markets', '22 files', '18 checks', '3 items, each with a state', '2 flags'])
    expect(m.person[0]!.sub).toBe('1 of 3 decided')
  })

  it('shows the validation of a step, and only for the steps that carry one', () => {
    const run = makeRun()
    run.steps = run.steps.map((s) => (s.n === 3 ? { ...s, validation: { check: 'columns and row counts', ok: true, detail: '22 files' } } : s))
    const m = buildFlowModel(run, workflow, 22)
    expect(m.code[2]!.validation).toEqual({ check: 'columns and row counts', ok: true, detail: '22 files' })
    expect(m.code[3]!.validation).toBeNull()
  })

  it('keeps the recheck not started while a person has not decided, and the judge not started until it has marked', () => {
    const waiting = buildFlowModel(makeRun((n) => (n < 12 ? 'done' : n === 12 ? 'waiting' : ('done' as StepStatus))), workflow, 22)
    expect(waiting.person.map((n) => n.status)).toEqual(['waiting', 'idle'])
    expect(waiting.agents.at(-1)!.status).toBe('idle')
    const judged = buildFlowModel(makeRun(undefined, { judge: { scenario: 'practice' } as never }), workflow, 22)
    expect(judged.agents.at(-1)!.status).toBe('done')
  })

  it('says where the run is, once, for the whole flow', () => {
    expect(buildFlowModel(makeRun((n) => (n < 12 ? 'done' : n === 12 ? 'waiting' : 'idle')), workflow, 22).exec).toEqual({ tone: 'wait', text: 'Step 12 is waiting for a person to decide' })
    expect(buildFlowModel(null, workflow, 22).hasRun).toBe(false)
  })
})

describe('the numbers in the card', () => {
  it('labels what is counted: flagged items in the headline, checks by state in the legend, and never a bare question mark', () => {
    const m = buildFlowModel(makeRun(undefined, { findings: null, drafts: [] }), workflow, 22)
    expect(m.card.big!.small).toBe('flagged items: 1 discrepancy · 1 missing evidence · 0 explained')
    expect(m.card.legend.reduce((n, l) => n + l.count, 0)).toBe(18)
    expect(m.card.flow).toBe('22 files → 2 flags → findings pending → 0 sent')
    expect(m.card.flow).not.toContain('?')
  })

  it('says pending where the server wrote a question mark, and counts the findings once there are some', () => {
    const served = buildFlowModel(makeRun(undefined, { canvas: { flow: '22 files → 27 flags → ? findings → 0 sent' } as never }), workflow, 22)
    expect(served.card.flow).toBe('22 files → 27 flags → pending findings → 0 sent')
    expect(buildFlowModel(makeRun(), workflow, 22).card.flow).toContain('2 findings')
  })

  it('takes the head, the flow line and the files from the canvas the server sends, which holds those three and nothing else', () => {
    const run = real.run.saved
    expect(Object.keys(run.canvas!).sort()).toEqual(['cardHead', 'flow', 'totals'])
    const m = buildFlowModel(run, real.meta.workflow, null)
    expect(m.card.head).toBe(run.canvas!.cardHead)
    expect(m.card.flow).toBe(run.canvas!.flow)
    expect(run.canvas!.totals!.files).toBe(22)
  })

  it('says it has no markets before the run has read them', () => {
    expect(buildFlowModel(null, workflow, 22).card.head).toBe('no markets yet')
  })
})

describe('the flow, with the number check out of date', () => {
  it('says out of date, not failed, when the saved run was loaded after the limit was set', () => {
    const model = buildFlowModel(real.run.savedLate, real.meta.workflow, 22)
    const node = [...model.code, ...(model.lead ? [model.lead] : []), ...model.agents, ...model.person].find((n) => n.step === 10)
    expect(node).toMatchObject({ status: 'out_of_date', sub: 'out of date: run the agents again' })
    expect(model.exec).toEqual({ tone: 'wait', text: 'Cite check is out of date: a setting changed after the agents wrote. Run the agents again' })
  })

  it('says out of date on the number check node and keeps its check as held, not as failed', () => {
    const model = buildFlowModel(real.run.outOfDate, real.meta.workflow, 22)
    const node = [...model.code, ...(model.lead ? [model.lead] : []), ...model.agents, ...model.person].find((n) => n.step === 10)
    expect(node).toMatchObject({ status: 'out_of_date', sub: 'out of date: run the agents again' })
    expect(node!.validation).toMatchObject({ ok: true })
  })
})
