import { describe, expect, it } from 'vitest'
import { aScheduler } from '../../test/scheduler'
import { jobLine, nextJobWords, schedulerWords, startsWords, zoneWords } from './schedulerWords'

describe('what the scheduler says of itself, in the server\'s own figures', () => {
  it('says it is off, and the next job in the schedule\'s own time', () => {
    expect(schedulerWords(aScheduler())).toBe('Off. Next: pre-open, Thu 5 Nov 07:00 UTC.')
  })

  it('says who started it, when, and whether it runs from this App or from outside', () => {
    const ours = aScheduler({ running: true, ours: true, started_by: 'Ana Ruiz', started_at: '2026-11-04T07:00:00Z' })
    expect(schedulerWords(ours)).toBe('On: started by Ana Ruiz at 07:00 from this App. Next: pre-open, Thu 5 Nov 07:00 UTC.')
    expect(schedulerWords({ ...ours, ours: false })).toContain('from outside this App')
  })

  it('says the schedule is the example one when it is, and that no job is due when none is', () => {
    expect(schedulerWords(aScheduler({ is_example: true, next: [] }))).toBe('Off. No job is due. This is the example schedule, not one a person set.')
    expect(nextJobWords(aScheduler({ next: [] }))).toBe('No job is due.')
  })

  it('says the next job is not recorded when the server could not read the schedule, and never that none is due', () => {
    expect(nextJobWords(aScheduler({ next: null }))).toBe('Next job: not recorded.')
  })

  it('says what it can of a schedule it could not read: off, the next job not recorded, and no word of the example', () => {
    const unread = aScheduler({ jobs: null, next: null, last: null, is_example: null, timezone: null, problem: 'config/schedule.json is not valid JSON.' })
    expect(schedulerWords(unread)).toBe('Off. Next job: not recorded.')
  })
})

describe('what each job does with the agents', () => {
  const [PRE_OPEN, AGENTS] = aScheduler().jobs ?? []
  if (PRE_OPEN === undefined || AGENTS === undefined) throw new Error('The sample scheduler has two jobs.')

  it('says in the table whether a job starts the agents, and the most it may cost, as the server wrote it', () => {
    const unpriced = startsWords({ ...AGENTS, max_budget_usd: null })
    expect([startsWords(PRE_OPEN), startsWords(AGENTS), unpriced]).toEqual(['Not started', 'Starts them, up to $5.00', 'Starts them'])
  })

  it('lists a job in the dialog of Start with its time in the schedule\'s own zone', () => {
    expect(jobLine(PRE_OPEN, 'UTC')).toBe('pre-open at 07:00 UTC: does not start the agents.')
    expect(jobLine(AGENTS, 'Europe/London')).toBe('agents at 07:20 Europe/London: starts the agents, up to $5.00.')
  })

  it('says that the zone is not recorded when the server named none, and never leaves the time without a zone or with a blank one', () => {
    expect(zoneWords(null)).toBe('time zone not recorded')
    expect(zoneWords('UTC')).toBe('UTC')
    expect(jobLine(PRE_OPEN, null)).toBe('pre-open at 07:00 time zone not recorded: does not start the agents.')
  })
})
