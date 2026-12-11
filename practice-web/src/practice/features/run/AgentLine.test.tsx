import { cleanup, render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import type { AgentRecord, Ready, ReadyCheck } from '../../../shared/api/types'
import { sessionStore } from '../../state/session'
import { AgentLine } from './AgentLine'

afterEach(() => {
  cleanup()
  sessionStore.set({ handover: null, ready: null })
})

const reason = 'Claude Code 2.1.98 is older than 2.1.284, which the pinned models need: it would stop a run at once with an unknown model.'
const unavailable: AgentRecord = { state: 'unavailable', reason, saved: false, at: '2026-12-01T20:16:20Z' }
const check = (key: string, level: ReadyCheck['level']): ReadyCheck => ({ key, ok: level !== 'fix', level, text: `${key}.` })
const ready = (version: ReadyCheck['level']): Ready => ({ checks: [check('claude', 'ok'), check('version', version), check('signin', 'ok')], summary: '' })
const line = () => screen.getByLabelText('The agents')

describe('where the agent stage stands, on the board and in the system view', () => {
  it('says the agents are unavailable, with the recorded reason, until the machine is checked and found unable to start them', () => {
    render(<AgentLine agent={unavailable} />)
    expect(within(line()).getByText('Agents unavailable')).toBeTruthy()
    expect(line().textContent).toContain(reason)
    cleanup()
    sessionStore.set({ handover: null, ready: ready('fix') })
    render(<AgentLine agent={unavailable} />)
    expect(within(line()).getByText('Agents unavailable')).toBeTruthy()
  })

  it('says the last start did not go through, with its time, and that the agents can start now, once the check of this machine finds nothing in the way', () => {
    sessionStore.set({ handover: null, ready: ready('ok') })
    render(<AgentLine agent={unavailable} />)
    expect(within(line()).getByText('Last attempt')).toBeTruthy()
    expect(line().textContent).toContain('The last start did not go through (at 20:16 UTC). The agents can start now: press Start.')
    expect(line().textContent).not.toMatch(/unavailable|older than/i)
  })

  it('leaves the other states as the server says them', () => {
    sessionStore.set({ handover: null, ready: ready('ok') })
    render(<AgentLine agent={{ state: 'over_budget', reason: 'It hit its limit.', saved: false }} />)
    expect(within(line()).getByText('Over budget')).toBeTruthy()
    expect(line().textContent).toContain('It hit its limit.')
  })
})
