import { describe, expect, it } from 'vitest'
import type { StepStatus, StepWho } from '../api/pipeline'
import { STATUS_WORD, WHO_MEANS, WHO_WORD } from './stepWords'

describe('the words of a step', () => {
  it('says where a step stands in the desk\'s words, one for each word the server uses, and never the raw word', () => {
    const stands: Record<StepStatus, string> = {
      idle: 'Not reached',
      done: 'Done',
      waiting: 'Waiting for a person',
      active: 'Working now',
      failed: 'Failed',
      out_of_date: 'Out of date',
    }
    expect(STATUS_WORD).toEqual(stands)
  })

  it('says who does a step as the one mark says it on every screen: Code, AI, Person', () => {
    const who: Record<StepWho, string> = { code: 'Code', agent: 'AI', person: 'Person' }
    expect(WHO_WORD).toEqual(who)
  })

  it('says what each mark means, in the order Code, AI, a person', () => {
    expect(Object.keys(WHO_MEANS)).toEqual(['code', 'agent', 'person'])
    expect(WHO_MEANS.code.title).toBe('Code · deterministic')
    expect(WHO_MEANS.agent.title).toBe('AI (Claude) · non-deterministic')
    expect(WHO_MEANS.person.title).toBe('A person')
  })
})
