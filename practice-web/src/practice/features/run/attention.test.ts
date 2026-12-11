import { describe, expect, it } from 'vitest'
import type { AgentStatus } from '../../../shared/api/types'
import { failingCitations, makeRun } from '../../test/runState'
import { real } from '../../test/real'
import { attention } from './attention'

const now = Date.parse('2026-11-04T07:10:00Z')
const idleAgent: AgentStatus = { running: false, scenario: null, started_at: null }

describe('the sentence at the top of the system view', () => {
  it('says there is no run, and offers to run the checks', () => {
    const empty = makeRun(() => 'idle', { run: null })
    expect(attention({ day: 'practice', run: empty, agent: idleAgent, now })).toEqual({
      tone: 'idle', text: 'The system has not run on practice yet. Run its checks here.', action: { id: 'engine', label: 'Run the checks' },
    })
    expect(attention({ day: 'practice', run: null, agent: null, now }).action?.id).toBe('engine')
  })

  it('says how many drafts wait and what was flagged, with a button to decide them', () => {
    expect(attention({ day: 'practice', run: makeRun(), agent: idleAgent, now })).toEqual({
      tone: 'wait', text: '2 drafts are waiting for you. The checks flagged 1 discrepancy and 1 missing evidence.', action: { id: 'review', label: 'Review the drafts' },
    })
  })

  it('says "is" and "the draft" for one draft', () => {
    const one = makeRun(undefined, { drafts: makeRun().drafts.slice(0, 1) })
    const a = attention({ day: 'practice', run: one, agent: idleAgent, now })
    expect(a.text).toMatch(/^1 draft is waiting for you/)
    expect(a.action?.label).toBe('Review the draft')
  })

  it('says which step the agent is on and for how long, while it works', () => {
    const run = makeRun((n) => (n < 8 ? 'done' : n === 8 ? 'active' : 'idle'))
    const agent: AgentStatus = { running: true, scenario: 'practice', started_at: '2026-11-04T07:07:55Z' }
    expect(attention({ day: 'practice', run, agent, now })).toEqual({ tone: 'run', text: 'The agents are working on "Investigate what is open". It has been going for 2 min 05 s.', action: null })
  })

  it('ignores an agent that works on another day', () => {
    const agent: AgentStatus = { running: true, scenario: 'held_out', started_at: '2026-11-04T07:07:55Z' }
    expect(attention({ day: 'practice', run: makeRun(), agent, now }).tone).toBe('wait')
  })

  it('puts a failed step first, with what it found', () => {
    const run = makeRun((n) => (n < 11 ? 'done' : n === 11 ? 'failed' : 'idle'), { citation_check: failingCitations(['x']) })
    const a = attention({ day: 'practice', run, agent: idleAgent, now })
    expect(a.tone).toBe('fail')
    expect(a.text).toBe('"Check every quote" failed. 1 quote does not match its file. Fix the findings and run the check again.')
  })

  it('says every draft is decided once they all are', () => {
    const decided = makeRun(undefined, { drafts: makeRun().drafts.map((d) => ({ ...d, decision: { decision: 'rejected' as const, by: 'Bo', role: 'aomc_analyst', at: 'x', story_at: '07:54', note: 'no', standing: 'current' as const } })) })
    expect(attention({ day: 'practice', run: decided, agent: idleAgent, now })).toMatchObject({ tone: 'done', text: 'All 3 drafts have been decided.', action: null })
  })

  it('says the agent failed, with its last line and what to do, before anything else', () => {
    const failed = { running: false, scenario: 'practice', started_at: null, exit_code: 1, duration_s: 0.1, last_text: 'Not logged in · Please run /login' }
    const text = attention({ day: 'practice', run: makeRun(), agent: failed, now }).text
    expect(text).toBe("The agents could not start. Not logged in · Please run /login Claude Code isn't signed in on this machine. In a terminal, run `claude`, type /login, then press Start again.")
    expect(attention({ day: 'practice', run: null, agent: failed, now })).toMatchObject({ tone: 'fail', action: null })
  })

  it('counts a draft whose text changed after it was decided as waiting again', () => {
    const run = makeRun(undefined, { drafts: makeRun().drafts.map((d) => ({ ...d, decision: { decision: 'approved' as const, by: 'Bo', role: 'aomc_analyst', at: 'x', story_at: '07:54', note: '', standing: 'changed' as const } })) })
    expect(attention({ day: 'practice', run, agent: idleAgent, now }).text).toMatch(/^3 drafts are waiting/)
  })

  it('says where the agent comes in, and does not tell anyone to start it, before the full run starts', () => {
    const checked = makeRun((n) => (n <= 6 ? 'done' : 'idle'), { drafts: [], findings: null, citation_check: null })
    const text = attention({ day: 'practice', run: checked, agent: idleAgent, now }).text
    expect(text).toBe('The checks flagged 1 discrepancy and 1 missing evidence. The agents look into these when the full run starts.')
    expect(text).not.toMatch(/terminal|ask the agent/i)
  })

  it('has nothing to hand to the agent when nothing is flagged, and says so without a pointer', () => {
    const clean = makeRun((n) => (n <= 6 ? 'done' : 'idle'), { drafts: [], findings: null, citation_check: null, checks: makeRun().checks.map((c) => ({ ...c, items: [] })) })
    expect(attention({ day: 'practice', run: clean, agent: idleAgent, now }).text).toBe('The checks flagged nothing.')
  })

  it('points to the next thing to do once the agent has written its findings', () => {
    const found = makeRun((n) => (n <= 9 ? 'done' : 'idle'), { drafts: [], citation_check: null })
    expect(attention({ day: 'practice', run: found, agent: idleAgent, now }).text).toBe('The checks flagged 1 discrepancy and 1 missing evidence. Next, code checks the quotes.')
  })
})

describe('the sentence when the number check is out of date', () => {
  const stale = () => real.run.outOfDate

  it("says it with the server's own sentence, as a wait and not a failure, and says how many drafts can be decided now", () => {
    const a = attention({ day: 'practice', run: stale(), agent: idleAgent, now })
    const sentence = stale().steps.find((s) => s.key === 'cite')!.summary
    expect(a).toEqual({ tone: 'wait', text: `${sentence} 3 drafts can be decided now.`, action: { id: 'review', label: 'Review the drafts' } })
    expect(a.text).toMatch(/^The findings are out of date: .*the borrow limit was not set and is now 0\.85.*Run the agent again\. 3 drafts can be decided now\.$/)
  })

  it('offers no button when every draft that waits is held, and says "draft" for one that can be decided', () => {
    const sentence = stale().steps.find((s) => s.key === 'cite')!.summary
    const held = { ...stale(), drafts: stale().drafts.map((d) => ({ ...d, blocked: ['This draft is out of date.'] })) }
    expect(attention({ day: 'practice', run: held, agent: idleAgent, now })).toEqual({ tone: 'wait', text: sentence, action: null })
    const one = { ...stale(), drafts: stale().drafts.map((d, i) => (i === 0 ? d : { ...d, blocked: ['Held.'] })) }
    expect(attention({ day: 'practice', run: one, agent: idleAgent, now })).toMatchObject({ text: `${sentence} 1 draft can be decided now.`, action: { id: 'review', label: 'Review the draft' } })
  })

  it('comes after a step that really failed, and before the drafts that wait for a person', () => {
    const failed = { ...stale(), steps: stale().steps.map((s) => (s.n === 3 ? { ...s, status: 'failed' as const } : s)) }
    expect(attention({ day: 'practice', run: failed, agent: idleAgent, now }).tone).toBe('fail')
  })
})
