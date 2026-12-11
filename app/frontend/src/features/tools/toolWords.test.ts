import { ApiError } from '@shared/api/errors'
import { describe, expect, it } from 'vitest'
import { aChecksRun, anAgentsStarted, aPathRun, aRecheckStarted, aResetAnswer, aSavedRun, aScoreRun } from './test/answers'
import { failed, refused, saidAgents, saidChecks, saidPath, saidRecheck, saidReset, saidSavedRun, saidScheduler, saidScore, saidStopped } from './toolWords'

describe('what a tool said: its own words, and each line keyed the same way each time', () => {
  it('keys a line of the checks by the engine\'s own name for the step, and says it with the step number and the summary', () => {
    const lines = [{ n: 1, key: 'trigger', summary: 'The clock says 07:45.' }, { n: 2, key: 'inputs', summary: '22 files.' }]
    const said = saidChecks(aChecksRun({ run_id: 'practice-1', lines }))
    expect(said.text).toBe('The checks ran. Run practice-1.')
    expect(said.run).toBe('practice-1')
    expect(said.lines).toEqual([
      { key: 'trigger', text: 'Step 1: The clock says 07:45.' },
      { key: 'inputs', text: 'Step 2: 22 files.' },
    ])
  })

  it('keeps the engine\'s key for a line whose summary is the same as another\'s', () => {
    const said = saidChecks(aChecksRun({ lines: [{ n: 3, key: 'a', summary: 'Same.' }, { n: 3, key: 'b', summary: 'Same.' }] }))
    expect(said.lines.map((line) => line.key)).toEqual(['a', 'b'])
  })

  it('keys the lines of a saved run and of a score by their words, and again by which time when a line comes twice', () => {
    const saved = saidSavedRun(aSavedRun({ loaded: ['runs/a.json', 'runs/a.json'] }))
    expect(saved.lines).toEqual([{ key: 'runs/a.json', text: 'runs/a.json' }, { key: 'runs/a.json#1', text: 'runs/a.json' }])
    expect(saidScore({ ...aScoreRun(), lines: [{ label: 'Facts', got: 3, of: 4 }] }).lines).toEqual([{ key: 'Facts 3 of 4', text: 'Facts 3 of 4' }])
  })

  it('says how the number check and the path check stood after the saved run was loaded', () => {
    expect(saidSavedRun(aSavedRun({ cite_passed: true, path_passed: false })).text)
      .toBe('The saved run is loaded into the sandbox copy. Number check: passed. Path check: did not pass.')
  })

  it('says the scorecard as the scorer wrote it', () => {
    expect(saidScore(aScoreRun()).text).toBe('Scorecard: practice')
  })

  it('says what a run of the agents may use in the server\'s own numbers and model, and when it started', () => {
    const said = saidAgents(anAgentsStarted())
    expect(said.text).toBe('The agents started at 2026-11-04 07:50:00Z on claude-opus-5-5. They may use 100 turns, 30 minutes and $10.00.')
    expect(said.lines).toEqual([])
  })

  it('names no cost when the job card holds no number for it, and does not print null', () => {
    const said = saidAgents({ ...anAgentsStarted(), limits: { ...anAgentsStarted().limits, max_budget_usd: null } })
    expect(said.text).toBe('The agents started at 2026-11-04 07:50:00Z on claude-opus-5-5. They may use 100 turns and 30 minutes.')
  })

  it('says the plain things plainly: a stop, a recheck, the scheduler on and off, the path check and the new copy', () => {
    expect(saidStopped().text).toBe('The run of the agents was asked to stop. The steps say where it stopped.')
    expect(saidRecheck(aRecheckStarted()).text).toBe('The recheck started at 2026-11-04 07:50:00Z.')
    expect([saidScheduler(true).text, saidScheduler(false).text]).toEqual(['The scheduler is on.', 'The scheduler is off.'])
    expect(saidPath(aPathRun({ passed: true })).text).toBe('The path check passed. Nine separate lines, no blended score.')
    expect(saidPath(aPathRun({ passed: false })).text).toMatch(/^The path check did not pass\./)
    expect(saidReset(aResetAnswer()).text).toBe(
      'The sandbox was made again from the repo at 2026-11-04 07:50:00Z. What was decided in the old copy goes with it.',
    )
  })

  it('starts a refusal with the word Refused, so that it differs from an answer by its words and not by its colour', () => {
    expect(refused('There is no saved run.')).toEqual({ text: 'Refused: There is no saved run.', lines: [] })
  })

  it('says a refusal after the word Refused, and a failure that is not a refusal as the client said it, never as the server\'s word', () => {
    const refusal = new ApiError(403, 'person_not_saved', 'Dana Fox is not a saved person.')
    expect(failed(refusal)).toEqual({ text: 'Refused: Dana Fox is not a saved person.', lines: [] })
    expect(failed(new ApiError(0, 'network', 'The server could not be reached.'))).toEqual({ text: 'The server could not be reached.', lines: [] })
    expect(failed(new ApiError(503, 'log_unwritable', 'The desk log cannot be written.'))).toEqual({ text: 'The desk log cannot be written.', lines: [] })
  })
})
