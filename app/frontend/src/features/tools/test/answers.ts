// What the tools answer when a person starts them, key for key as the server sends it (contract/real/*.checks.json, *.agents.json and the rest).
// Each answer carries the id the server gave the process it started, as GET /processes lists it (the server's ids are opaque, as `p1` is here).
import type { AgentsStarted, ChecksRun, PathRun, RecheckStarted, ResetAnswer, SavedRun, ScoreRun } from '../types'

/** The id of the process a start answers with: the page follows it in GET /processes/{id}. */
export const PROCESS = 'p1'

/** The checks ran: one line for each of the first steps, keyed by the engine's own name for it. */
export const aChecksRun = (run: Partial<ChecksRun> = {}): ChecksRun => ({
  ok: true,
  run_id: 'practice-20261104T075000Z',
  process: PROCESS,
  lines: [
    { n: 1, key: 'trigger', summary: 'The clock says 07:45.' },
    { n: 2, key: 'context', summary: '4 markets: 3 pre-open, 1 post-close.' },
  ],
  ...run,
})

export const anAgentsStarted = (): AgentsStarted => ({
  ok: true,
  started_at: '2026-11-04T07:50:00Z',
  limits: { model: 'claude-opus-5-5', max_turns: 100, max_minutes: 30, max_budget_usd: '$10.00' },
  process: PROCESS,
})

export const aRecheckStarted = (): RecheckStarted => ({ ok: true, started_at: '2026-11-04T07:50:00Z', process: PROCESS })

export const aScoreRun = (): ScoreRun => ({
  ok: true,
  report: 'Scorecard: practice',
  process: PROCESS,
  lines: [{ label: 'Engine check states', got: 18, of: 18 }, { label: 'Engine item states', got: 82, of: 82 }],
})

export const aPathRun = (run: Partial<PathRun> = {}): PathRun => ({
  ok: true,
  passed: false,
  process: PROCESS,
  report: 'Nine separate lines, no blended score.',
  result: null,
  ...run,
})

export const aSavedRun = (run: Partial<SavedRun> = {}): SavedRun => ({
  ok: true,
  loaded: ['runs/practice'],
  cite_passed: true,
  path_passed: false,
  process: PROCESS,
  ...run,
})

export const aResetAnswer = (): ResetAnswer => ({ ok: true, made_at: '2026-11-04T07:50:00Z', process: PROCESS })
