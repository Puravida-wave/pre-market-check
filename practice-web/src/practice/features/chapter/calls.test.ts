import { describe, expect, it } from 'vitest'
import type { ActivityEvent } from '../../../shared/api/types'
import { event } from '../../test/practiceFixtures'
import { checksRun, isRun, whoOf } from './calls'

/** A line of the guard's log as the server sends it: the session's own Claude is named "agent", and a command is of kind `command`. */
const line = (text: string, patch: Partial<ActivityEvent> = {}): ActivityEvent => event(1, text, { actor: 'agent', ...patch })
const engine = (text: string, patch: Partial<ActivityEvent> = {}): ActivityEvent => line(text, { source: 'engine', actor: 'engine', ...patch })

describe('whether a call is of the agents\' own run', () => {
  it('is of the run when the app relays it from the agents', () => {
    expect(isRun(line('handed work to prices-positions', { source: 'agent', kind: 'delegate' }))).toBe(true)
  })

  it('is of the run when the guard logged it in the run\'s session, which the server marks', () => {
    expect(isRun(line('read inputs/practice/alerts_check.csv', { kind: 'read', run: true }))).toBe(true)
    expect(isRun(line('read inputs/practice/borrow_check.csv', { kind: 'read', actor: 'prices-positions', run: true }))).toBe(true)
  })

  it('is not of the run when the guard logged it with no mark: Claude Code in the terminal made it', () => {
    expect(isRun(line('read inputs/practice/alerts_check.csv', { kind: 'read' }))).toBe(false)
    expect(isRun(line('read inputs/practice/alerts_check.csv', { kind: 'read', run: false }))).toBe(false)
    expect(isRun(line('read inputs/practice/borrow_check.csv', { kind: 'read', actor: 'prices-positions' }))).toBe(false)   // a helper of the terminal's Claude
  })

  it('is not of the run when the engine or a person did it', () => {
    expect(isRun(engine('ran steps 1 to 6 for practice'))).toBe(false)
    expect(isRun(line('saved who they are: Ana Ruiz, AOMC analyst', { source: 'person', kind: 'decision', actor: 'Ana Ruiz' }))).toBe(false)
  })
})

describe('who made a call, as the page says it', () => {
  it('says the session\'s own Claude as what it is on the page: Claude Code beside a prompt, the lead where the agents run', () => {
    const own = line('ran python3 -m premarket run practice')
    expect(own.actor).toBe('agent')
    expect(whoOf(own, 'Claude Code')).toBe('Claude Code')
    expect(whoOf(own, 'lead')).toBe('lead')
  })

  it('says the same for a call with no name', () => {
    const unnamed = line('wrote runs/practice/findings.json', { kind: 'write', actor: '' })
    expect(whoOf(unnamed, 'Claude Code')).toBe('Claude Code')
    expect(whoOf(unnamed, 'lead')).toBe('lead')
  })

  it('keeps a helper\'s own name', () => {
    const helper = line('read inputs/practice/borrow_check.csv', { kind: 'read', actor: 'prices-positions' })
    expect(whoOf(helper, 'Claude Code')).toBe('prices-positions')
    expect(whoOf(helper, 'lead')).toBe('prices-positions')
  })

  it('keeps the engine and the stop check as the log names them', () => {
    expect(whoOf(engine('ran steps 1 to 6 for practice'), 'Claude Code')).toBe('engine')
    expect(whoOf(engine('ran steps 1 to 6 for practice'), 'lead')).toBe('engine')
    expect(whoOf(line('let the run end', { kind: 'finish', actor: 'stop check' }), 'Claude Code')).toBe('stop check')
    expect(whoOf(line('let the run end', { kind: 'finish', actor: 'stop check' }), 'lead')).toBe('stop check')
  })
})

describe('the run of the code checks a call made', () => {
  it('gives the command as it was typed, without the word ran', () => {
    expect(checksRun(line('ran python3 -m premarket run practice'))).toEqual({ command: 'python3 -m premarket run practice' })
    expect(checksRun(line('ran python3 -m premarket run sample_day'))).toEqual({ command: 'python3 -m premarket run sample_day' })
  })

  it('keeps the words typed after the day', () => {
    expect(checksRun(line('ran python3 -m premarket run practice --at 07:45'))).toEqual({ command: 'python3 -m premarket run practice --at 07:45' })
  })

  it('gives the same for a helper and for a call of the agents\' own run', () => {
    expect(checksRun(line('ran python3 -m premarket run practice', { actor: 'prices-positions' }))).toEqual({ command: 'python3 -m premarket run practice' })
    expect(checksRun(line('ran python3 -m premarket run practice', { run: true }))).toEqual({ command: 'python3 -m premarket run practice' })
  })

  it('reads the typed command only from a line of the guard: the same words on a line the app relays from the agents, or on a person\'s line, give nothing', () => {
    expect(checksRun(line('ran python3 -m premarket run practice', { source: 'hook' }))).toEqual({ command: 'python3 -m premarket run practice' })
    expect(checksRun(line('ran python3 -m premarket run practice', { source: 'agent' }))).toBeNull()
    expect(checksRun(line('ran python3 -m premarket run practice', { source: 'agent', run: true }))).toBeNull()
    expect(checksRun(line('ran python3 -m premarket run practice', { source: 'agent', actor: 'prices-positions' }))).toBeNull()
    expect(checksRun(line('ran python3 -m premarket run practice', { source: 'person', actor: 'Ana Ruiz' }))).toBeNull()
  })

  it('reads the engine\'s own words only from a line of the engine', () => {
    expect(checksRun(line('ran steps 1 to 6 for practice', { source: 'agent' }))).toBeNull()
    expect(checksRun(line('ran steps 1 to 6 for practice', { source: 'person', actor: 'Ana Ruiz' }))).toBeNull()
  })

  it('gives nothing for a call of another kind, whatever its words', () => {
    expect(checksRun(line('ran python3 -m premarket run practice', { kind: 'read' }))).toBeNull()
    expect(checksRun(line('ran python3 -m premarket run practice', { kind: 'say' }))).toBeNull()
  })

  it('gives nothing for a call the guard stopped', () => {
    expect(checksRun(line('was blocked from running python3 -m premarket run practice', { kind: 'blocked', blocked: true }))).toBeNull()   // as the server words a stop
    expect(checksRun(line('ran python3 -m premarket run practice', { blocked: true }))).toBeNull()
  })

  it('gives a run with no command when the app\'s own button ran the checks: the engine\'s line', () => {
    expect(checksRun(engine('ran steps 1 to 6 for practice'))).toEqual({ command: null })
    expect(checksRun(engine('ran steps 1 to 6 for practice at 07:45'))).toEqual({ command: null })
    expect(checksRun(engine('ran steps 1 to 3 for practice in the post-open phase'))).toEqual({ command: null })
  })

  it('gives nothing for another line of the engine', () => {
    expect(checksRun(engine('checked the citations for practice: 14 of 14 found'))).toBeNull()
    expect(checksRun(engine('ran the AI judge on practice: 3 drafts'))).toBeNull()
    expect(checksRun(engine('loaded the saved run for practice: 9 files'))).toBeNull()
    expect(checksRun(engine('ran python3 -m premarket run practice'))).toBeNull()   // the engine types nothing
  })

  it('gives nothing for a command that is not a run of the checks', () => {
    expect(checksRun(line('ran python3 -m premarket cite practice'))).toBeNull()
    expect(checksRun(line('ran python3 -m premarket recheck practice'))).toBeNull()
    expect(checksRun(line('ran python3 -m premarket run'))).toBeNull()   // no day: nothing ran
    expect(checksRun(line('ran python3 -m premarket runs practice'))).toBeNull()
    expect(checksRun(line('ran git status'))).toBeNull()
    expect(checksRun(line('started the skill premarket-run practice'))).toBeNull()
  })

  it('gives nothing for a command that only names the run of the checks further on', () => {
    expect(checksRun(line('ran echo python3 -m premarket run practice'))).toBeNull()
    expect(checksRun(line('ran git log --grep="ran python3 -m premarket run practice"'))).toBeNull()
    expect(checksRun(line('ran steps 1 to 6 for practice'))).toBeNull()   // the engine's words on a line of the guard are not the engine's
  })
})
