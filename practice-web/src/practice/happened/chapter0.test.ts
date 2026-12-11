import { describe, expect, it } from 'vitest'
import { real } from '../test/real'
import type { Ready } from '../../shared/api/types'
import { practiceFacts } from '../test/practiceFixtures'
import { happenedFor, isTodo, type Happened, type Result } from '.'
import { checkedResult, deskResult, isReady, sentResult } from './chapter0'

const result = (h: Happened): Result => {
  if (isTodo(h)) throw new Error(`Expected a result, got: ${h.todo}`)
  return h
}
const good: Ready = { checks: [{ key: 'python3', ok: true, level: 'ok', text: 'Python 3.11 is installed.' }, { key: 'claude', ok: true, level: 'note', text: 'Claude Code 2.1 is installed.' }], summary: 'READY | python3 ok | claude ok' }
const bad: Ready = { checks: [{ key: 'python3', ok: true, level: 'ok', text: 'Python 3.11 is installed.' }, { key: 'guard_hook', ok: false, level: 'fix', text: 'The guard does not answer. Ask the facilitator.' }], summary: 'NOT READY | fix: guard_hook' }

describe('step 0: is this machine ready', () => {
  it('is ready when no line asks for a fix, and not when one does, or when the summary says so', () => {
    expect(isReady(good)).toBe(true)
    expect(isReady(bad)).toBe(false)
    expect(isReady({ ...good, summary: 'NOT READY | fix: x' })).toBe(false)
    expect(isReady({ checks: [], summary: 'READY' })).toBe(false)
    expect(isReady(null)).toBe(false)
  })

  it('asks for the check before it says anything', () => {
    expect(happenedFor(0, 3, practiceFacts())).toEqual({ todo: 'Press Check first.' })
    expect(happenedFor(0, 4, practiceFacts())).toEqual({ todo: 'Press Check in the third task first.' })
  })

  it('shows each line with a tick or a FIX and what to do', () => {
    const shown = result(checkedResult(bad))
    expect(shown).toMatchObject({ chip: { label: 'Needs a fix', tone: 'attention' }, headline: 'One thing needs fixing before you start', detail: 'Do what each FIX line says, then press Check again.' })
    expect(shown.cards.map((c) => [c.title, c.chip.label, c.text])).toEqual([
      ['Python3', 'OK', 'Python 3.11 is installed.'], ['Guard hook', 'FIX', 'The guard does not answer. Ask the facilitator.'],
    ])
    const all = result(checkedResult(good))
    expect(all).toMatchObject({ chip: { label: 'Ready', tone: 'good' }, headline: 'This machine is ready' })
    expect(all.cards.map((c) => c.chip.label)).toEqual(['OK', 'Note'])
    expect(result(checkedResult({ ...bad, checks: [bad.checks[1]!, { ...bad.checks[1]!, key: 'b' }] })).headline).toBe('2 things need fixing before you start')
  })

  it('says "Ready. Go to chapter 1." with a link when everything is in order, and what is left when it is not', () => {
    const ready = result(sentResult(good))
    expect(ready).toMatchObject({ chip: { label: 'Ready' }, headline: 'Ready. Go to chapter 1.' })
    expect(ready.cards[0]!.link).toEqual({ text: 'Go to chapter 1.', href: '#/1/1' })
    const open = result(sentResult(bad))
    expect(open).toMatchObject({ chip: { label: 'Needs a fix' }, headline: 'Not ready yet' })
    expect(open.cards).toEqual([])
  })

  it('has a line for the first two tasks, which have nothing to read', () => {
    expect(isTodo(happenedFor(0, 1, practiceFacts()))).toBe(true)
    expect(isTodo(happenedFor(0, 2, practiceFacts()))).toBe(true)
  })

  it('reads the facts the screen holds: the last check of this machine', () => {
    expect(result(happenedFor(0, 3, practiceFacts({ ready: good }))).headline).toBe('This machine is ready')
  })
})

describe('step 0, you and your desk', () => {
  // The roles are the desk's own, as the server sends them.
  const roles = real.desk.saved.roles
  const me = (role: string, codes: boolean) => ({ me: { name: 'Ana Ruiz', role, codes, set_at: '2026-12-01T00:14:50Z', story_at: '07:45' }, roles })

  it('asks who you are first', () => {
    expect(happenedFor(0, 5, practiceFacts())).toEqual({ todo: 'Say who you are first. Your name goes on every limit, decision and answer.' })
    expect(isTodo(deskResult({ me: null, roles }))).toBe(true)
  })

  it('says what the role may decide, in plain words', () => {
    const aomc = result(deskResult(me('aomc_analyst', true)))
    expect(aomc.headline).toBe('You are Ana Ruiz, AOMC analyst')
    expect(aomc.cards[0]).toMatchObject({ chip: { label: 'Decides' }, text: 'You may approve or reject drafts. Everyone else is refused, in plain words.' })
    expect(result(deskResult(me('execution_trader', true))).cards[0]!.text).toContain('decide hold or trade for a market')
    expect(result(deskResult(me('engineer', true))).cards[0]).toMatchObject({ chip: { label: 'Reads' }, text: 'You build and read. Deciding a draft or a market belongs to the desk.' })
  })

  it('says whether the tasks for people who code are on, and reads the facts the screen holds', () => {
    expect(result(deskResult(me('engineer', true))).cards[1]).toMatchObject({ chip: { label: 'On' }, text: 'They are for you.' })
    expect(result(deskResult(me('engineer', false))).cards[1]).toMatchObject({ chip: { label: 'Off' }, text: 'You can skip them: each says so.' })
    expect(result(happenedFor(0, 5, practiceFacts({ desk: me('engineer', true) }))).headline).toBe('You are Ana Ruiz, Engineer')
  })
})
