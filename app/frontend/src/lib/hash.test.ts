import { describe, expect, it } from 'vitest'
import { agentHrefOf, agentOf, agentPathOf, AGENTS_PART, hrefOf } from './hash'

describe('the address of a screen', () => {
  it('is the screen after the #, as the router reads it', () => {
    expect(hrefOf('approvals')).toBe('#/approvals')
  })

  it('names a part of the screen when it has one', () => {
    expect(hrefOf('run', 'trigger')).toBe('#/run/trigger')
  })
})

describe('the address of an agent', () => {
  it('is on Run, in its part `agents`, by the name the server gave: #/run/agents/<name>', () => {
    expect(AGENTS_PART).toBe('agents')
    expect(agentHrefOf('premarket-run')).toBe('#/run/agents/premarket-run')
  })

  it('is the same address for the router, without its #', () => {
    expect(agentPathOf('premarket-run')).toBe('/run/agents/premarket-run')
  })

  it('writes a name as the router reads it back, a name with a space or a slash too', () => {
    expect(agentHrefOf('a b/c')).toBe('#/run/agents/a%20b%2Fc')
  })
})

describe('the agent an address names', () => {
  it('is the name after #/run/agents/, as the router reads it', () => {
    expect(agentOf('#/run/agents/risk-changes')).toBe('risk-changes')
    expect(agentOf('#/run/agents/a%20b')).toBe('a b')
    expect(agentOf(agentHrefOf('a b/c'))).toBe('a b/c')
  })

  it('is none for an address of a step, of the part with no name, or of another screen', () => {
    expect(agentOf('#/run/judge')).toBeNull()
    expect(agentOf('#/run/agents')).toBeNull()
    expect(agentOf('#/run')).toBeNull()
    expect(agentOf('#/run/agents/100%')).toBeNull()
    expect(agentOf('#/logs')).toBeNull()
  })
})
