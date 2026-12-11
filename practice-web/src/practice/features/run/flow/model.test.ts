import { describe, expect, it } from 'vitest'
import type { StepStatus } from '../../../../shared/api/types'
import { real } from '../../../test/real'
import { makeRun, workflow } from '../../../test/runState'
import { buildFlowModel } from './model'

const tagsOf = (nodes: { tag: string }[]) => nodes.map((n) => n.tag)

describe('the run as a flow', () => {
  const model = buildFlowModel(makeRun(), workflow, 22)

  it('puts Code first, then the lead agent at step 7 after the findings, then the people who decide and what code does after, as slide 06 does', () => {
    expect(model.code.map((n) => n.step)).toEqual([1, 2, 3, 4, 5, 6])
    expect(model.lead).toMatchObject({ step: 7, title: "Hand the evidence to Claude's lead agent" })
    expect(model.person.map((n) => n.step)).toEqual([13, 14, 15, 16])
    expect(model.person.map((n) => n.id)).toEqual(['approval', 'hold_or_trade', 'recheck', 'remember'])
  })

  it('names the four read-only specialists, in place of one investigate node, all of step 8', () => {
    expect(model.helpers.map((n) => n.title)).toEqual(['Systems and connectivity', 'Prices and positions', 'Risk and changes', 'Forecasts and alphas'])
    expect(model.helpers.every((n) => n.step === 8 && n.who === 'agent' && n.method === 'read-only: Read, Grep, Glob')).toBe(true)
  })

  it('draws the drafts at step 10, the number check at 11 and the judge, step 12 of the run, between them and the people who decide', () => {
    const titles = model.agents.map((n) => n.title)
    expect(model.agents.map((n) => n.id)).toEqual(['correlate', 'drafts', 'cite', 'judge'])
    expect(model.agents.map((n) => n.step)).toEqual([9, 10, 11, 12])
    expect(titles.at(-1)).toBe('Mark the wording')
    expect(model.agents.at(-1)).toMatchObject({ step: 12, who: 'agent', tag: 'Agent · Judge', method: 'rubric scoring' })
  })

  it('tags every node in the form who · component, with one set of tags', () => {
    expect(tagsOf(model.code)).toEqual(['Code · Scheduler', 'Code · Calendar', 'Code · Validation', 'Code · Rule checks', 'Code · Classifier', 'Code · Evidence'])
    expect(model.lead!.tag).toBe('Agent · Orchestrator')
    expect(tagsOf(model.helpers)).toEqual(Array(4).fill('Agent · Subagent'))
    expect(tagsOf(model.agents)).toEqual(['Code + Agent · Join', 'Agent · Drafter', 'Code · Verifier', 'Agent · Judge'])
    expect(tagsOf(model.person)).toEqual(['Person · Approver', 'Person · Execution lead', 'Code · Re-run', 'Code · Memory'])
  })

  it('shows the code method under each node', () => {
    expect(model.code.map((n) => n.method)).toEqual(['cron scheduler', 'calendar lookup', 'typed schema', 'pure functions', 'ordered rules', 'JSON records'])
    expect([model.lead!, ...model.agents, ...model.person].map((n) => n.method)).toEqual(['Agent SDK', 'key join', 'routing table', 're-read source', 'rubric scoring', 'approval queue', 'the 07:55 board', 'fingerprint diff', 'labelled cases'])
  })

  it('draws the number check, the recheck and the remembering as Code, in the grey of Code, and the two decisions as a person\'s', () => {
    expect(model.agents.find((n) => n.id === 'cite')!.who).toBe('code')
    expect(model.person.map((n) => n.who)).toEqual(['person', 'person', 'code', 'code'])
  })

  it('draws every node of a step the workflow has, and none for a step the workflow lacks', () => {
    const without = { ...workflow, steps: workflow.steps.filter((s) => s.key !== 'hold_or_trade' && s.key !== 'remember') }
    expect(buildFlowModel(makeRun(), without, 22).person.map((n) => n.id)).toEqual(['approval', 'recheck'])
  })

  it('says which steps each lane holds, from the steps it draws', () => {
    expect(model.spans).toEqual({ code: '1 to 6', guard: '7 to 12', person: '13 to 16' })
  })
})

describe('what a node says about itself', () => {
  it('shows what each step found, from the run', () => {
    const m = buildFlowModel(makeRun(), workflow, 22)
    expect(m.code.map((n) => n.sub)).toEqual(['auto-phase run', '2 markets', '22 files', '18 checks', '3 items, each with a state', '2 flags'])
    expect(m.person[0]!.sub).toBe('1 of 3 decided')
  })

  it('says how far the hold or trade decision is in the server\'s own sentence once it has started, and nothing before', () => {
    const waiting = buildFlowModel(makeRun((n) => (n < 13 ? 'done' : n === 14 ? 'waiting' : 'idle')), workflow, 22)
    expect(waiting.person.find((n) => n.id === 'hold_or_trade')!.sub).toBe('server says hold_or_trade')
    const idle = buildFlowModel(makeRun((n) => (n < 13 ? 'done' : 'idle')), workflow, 22)
    expect(idle.person.find((n) => n.id === 'hold_or_trade')!.sub).toBe('')
    expect(idle.person.find((n) => n.id === 'remember')!.sub).toBe('')
  })

  it('shows the validation of a step, and only for the steps that carry one', () => {
    const run = makeRun()
    run.steps = run.steps.map((s) => (s.n === 3 ? { ...s, validation: { check: 'columns and row counts', ok: true, detail: '22 files' } } : s))
    const m = buildFlowModel(run, workflow, 22)
    expect(m.code[2]!.validation).toEqual({ check: 'columns and row counts', ok: true, detail: '22 files' })
    expect(m.code[3]!.validation).toBeNull()
  })

  it('keeps the recheck not started while the words are not approved, and shows the hold or trade decision as the server says it', () => {
    const waiting = buildFlowModel(makeRun((n) => (n < 13 ? 'done' : n === 13 || n === 14 ? 'waiting' : ('done' as StepStatus))), workflow, 22)
    expect(waiting.person.map((n) => n.status)).toEqual(['waiting', 'waiting', 'idle', 'done'])
    const decided = buildFlowModel(makeRun((n) => (n === 14 ? 'waiting' : 'done')), workflow, 22)
    expect(decided.person.map((n) => n.status)).toEqual(['done', 'waiting', 'done', 'done'])
  })

  it('takes the judge\'s standing from step 12, which is done only when the judge has run, and says what it is for once it has marked', () => {
    const idle = buildFlowModel(makeRun((n) => (n < 12 ? 'done' : 'idle')), workflow, 22)
    expect(idle.agents.at(-1)).toMatchObject({ id: 'judge', status: 'idle', sub: '' })
    const judged = buildFlowModel(makeRun((n) => (n < 13 ? 'done' : 'idle'), { judge: { scenario: 'practice' } as never }), workflow, 22)
    expect(judged.agents.at(-1)).toMatchObject({ status: 'done', sub: 'wording only, never findings' })
    const failed = buildFlowModel(makeRun((n) => (n === 12 ? 'failed' : n < 12 ? 'done' : 'idle')), workflow, 22)
    expect(failed.agents.at(-1)!.status).toBe('failed')
    expect(failed.exec).toEqual({ tone: 'fail', text: 'Stopped at judges' })
  })

  it('says where the run is, once, for the whole flow', () => {
    expect(buildFlowModel(makeRun((n) => (n < 13 ? 'done' : n === 13 ? 'waiting' : 'idle')), workflow, 22).exec).toEqual({ tone: 'wait', text: 'Step 13 is waiting for a person to decide' })
    expect(buildFlowModel(makeRun((n) => (n < 14 ? 'done' : n === 14 ? 'waiting' : 'idle')), workflow, 22).exec).toEqual({ tone: 'wait', text: 'Step 14 is waiting for a person to decide' })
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
    const node = [...model.code, ...(model.lead ? [model.lead] : []), ...model.agents, ...model.person].find((n) => n.step === 11)
    expect(node).toMatchObject({ id: 'cite', status: 'out_of_date', sub: 'out of date: run the agents again' })
    expect(model.exec).toEqual({ tone: 'wait', text: 'Number check is out of date: a setting changed after the agents wrote. Run the agents again' })
  })

  it('says out of date on the number check node and keeps its check as held, not as failed', () => {
    const model = buildFlowModel(real.run.outOfDate, real.meta.workflow, 22)
    const node = [...model.code, ...(model.lead ? [model.lead] : []), ...model.agents, ...model.person].find((n) => n.step === 11)
    expect(node).toMatchObject({ id: 'cite', status: 'out_of_date', sub: 'out of date: run the agents again' })
    expect(node!.validation).toMatchObject({ ok: true })
  })
})

describe('the flow from the run the server sent', () => {
  it('draws all 16 steps of the real workflow: the helpers stand for step 8, and every step is a node with the step it opens', () => {
    const model = buildFlowModel(real.run.judged, real.meta.workflow, null)
    const nodes = [...model.code, model.lead!, ...model.helpers, ...model.agents, ...model.person]
    expect([...new Set(nodes.map((n) => n.step))].sort((a, b) => a! - b!)).toEqual(Array.from({ length: 16 }, (_, i) => i + 1))
  })

  it('shows the judge done once judge.json is there, and not before', () => {
    expect(buildFlowModel(real.run.saved, real.meta.workflow, null).agents.at(-1)).toMatchObject({ id: 'judge', status: 'idle' })
    expect(buildFlowModel(real.run.judged, real.meta.workflow, null).agents.at(-1)).toMatchObject({ id: 'judge', status: 'done', validation: { ok: true } })
  })

  it('shows the hold or trade decision waiting as the server sends it, with how many due markets are decided', () => {
    const node = buildFlowModel(real.run.judged, real.meta.workflow, null).person.find((n) => n.id === 'hold_or_trade')!
    expect(node).toMatchObject({ step: 14, status: 'waiting', sub: real.run.judged.steps.find((s) => s.key === 'hold_or_trade')!.summary })
    expect(node.validation).toMatchObject({ ok: true })
    expect(buildFlowModel(real.run.checks, real.meta.workflow, null).person.find((n) => n.id === 'hold_or_trade')!.status).toBe('idle')
  })

  it('keeps the recheck not started while the approval waits, though the server says the recheck is done', () => {
    const run = real.run.at1415
    expect(run.steps.find((s) => s.key === 'recheck')!.status).toBe('done')
    expect(run.steps.find((s) => s.key === 'approval')!.status).toBe('waiting')
    expect(buildFlowModel(run, real.meta.workflow, null).person.find((n) => n.id === 'recheck')!.status).toBe('idle')
  })
})
