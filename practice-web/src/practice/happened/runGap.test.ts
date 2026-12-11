import { describe, expect, it } from 'vitest'
import type { AgentRecord, AgentStatus } from '../../shared/api/types'
import { practiceRun } from '../test/practiceFixtures'
import { real } from '../test/real'
import { hasFindings, runGap } from './runGap'

const agent = (patch: Partial<AgentStatus> = {}): AgentStatus => ({ running: false, scenario: 'practice', started_at: '2026-11-04T07:50:00Z', ...patch })
const gap = (run: Parameters<typeof runGap>[0]['run'], status: AgentStatus | null = null) => runGap({ run, agent: status, day: 'practice' })
/** The checks have run, and the server's record of the agent stage says this. */
const recorded = (record: Partial<AgentRecord> & Pick<AgentRecord, 'state' | 'reason'>, patch: Partial<typeof real.run.checks> = {}) => practiceRun({ agent: { saved: false, ...record }, ...patch })

describe('whether a run has the findings a task reads', () => {
  it('has them once the agents, or the saved run, wrote them, and not from the checks alone', () => {
    expect(hasFindings(real.run.saved)).toBe(true)
    expect(hasFindings(practiceRun())).toBe(false)
    expect(hasFindings(real.run.none)).toBe(false)
    expect(hasFindings(null)).toBe(false)
  })
})

describe('what stands between a task and the findings it reads', () => {
  it('is that the full run was not started, when the checks ran and nothing was ever asked of the agents', () => {
    expect(practiceRun().agent).toEqual({ state: 'not_started', reason: 'The agents have not started, so these are the findings of code alone.', saved: false })
    expect(gap(practiceRun())).toEqual({ kind: 'not_started' })
    expect(gap(real.run.none)).toEqual({ kind: 'not_started' })
  })

  it('is that the agents are working, while they work on this day in this app, and not while they work on another', () => {
    expect(gap(practiceRun(), agent({ running: true }))).toEqual({ kind: 'working' })
    expect(gap(practiceRun(), agent({ running: true, scenario: 'sample_day' }))).toEqual({ kind: 'not_started' })
  })

  it('is a start on record that has not ended, in the words and at the time the server wrote, when this app is not the one working on it', () => {
    // The server writes this at every start. It is what is left after a start from another terminal, or when the app was started again mid-run.
    const starting = recorded({ state: 'not_started', reason: 'The agent is starting, so nothing has been looked into yet.', at: '2026-12-02T12:36:44Z' })
    expect(gap(starting)).toEqual({ kind: 'attempt', reason: 'The agent is starting, so nothing has been looked into yet.', at: '12:36 UTC', open: true })
    // While this app works on it, that is what is said.
    expect(gap(starting, agent({ running: true }))).toEqual({ kind: 'working' })
  })

  it('is a start on record that ended without findings, in the server\'s words: switched off, could not run, or stopped at its limit', () => {
    expect(gap(recorded({ state: 'off', reason: 'The agent stage is switched off in config/flags.json.', at: '2026-12-02T12:36:44Z' }))).toEqual({ kind: 'attempt', reason: 'The agent stage is switched off in config/flags.json.', at: '12:36 UTC', open: false })
    expect(gap(recorded({ state: 'unavailable', reason: 'Claude Code was not found on this machine.' }))).toEqual({ kind: 'attempt', reason: 'Claude Code was not found on this machine.', at: '', open: false })
    expect(gap(recorded({ state: 'over_budget', reason: 'The run stopped at its limit of $10.' }))).toEqual({ kind: 'attempt', reason: 'The run stopped at its limit of $10.', at: '', open: false })
  })

  it('is a run that ended without findings, said so plainly, when the record says the agents ran and no finding is there', () => {
    const ran = { state: 'ran' as const, reason: 'The agent finished and wrote its findings.', at: '2026-12-02T12:42:42Z' }
    const ended = { kind: 'attempt', reason: "The agents' last run ended without findings.", at: '12:42 UTC', open: false }
    expect(gap(recorded(ran))).toEqual(ended)
    expect(gap(recorded(ran, { findings: { ...real.run.saved.findings!, findings: [] } }))).toEqual(ended)
  })

  it('is what this app saw of a run that stopped with an error, when the record of the day says nothing of a start', () => {
    expect(gap(practiceRun(), agent({ exit_code: 1, duration_s: 40, last_text: 'API Error: rate limit' }))).toEqual({ kind: 'attempt', reason: 'The agents stopped after 40 s.', at: '', open: false })
    expect(gap(practiceRun(), agent({ exit_code: 0, duration_s: 40 }))).toEqual({ kind: 'not_started' })
  })

  it('is nothing once the findings are there: the saved run, and a second run working over the first', () => {
    expect(gap(real.run.saved)).toBeNull()
    expect(gap(real.run.saved, agent({ running: true }))).toBeNull()
    expect(gap(real.run.saved, agent({ exit_code: 1, duration_s: 40 }))).toBeNull()
  })

  it('is nothing while the run of the day has not been read: the page says nothing it does not know', () => {
    expect(gap(null)).toBeNull()
    expect(gap(null, agent({ running: true }))).toBeNull()
  })
})
