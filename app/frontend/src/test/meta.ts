// What GET /meta answers, built for the tests of every screen that reads it (the bar, the forms that need a saved person, Settings), key for key as the
// server sends it. The values are those of the practice morning's recorded answers (contract/real/*.meta.json).
import type { DayInfo, Meta, Person, Role } from '../api/meta'

export const ROLES: Record<string, Role> = {
  aomc_analyst: { label: 'AOMC analyst', may: ['approve_drafts'] },
  execution_trader: { label: 'Execution trader', may: ['decide_hold_or_trade'] },
  engineer: { label: 'Engineer', may: [] },
}

export const ANA: Person = { name: 'Ana Ruiz', role: 'aomc_analyst', codes: true, set_at: '2026-12-01T21:36:52Z', story_at: '07:45' }
export const TOM: Person = { name: 'Tom Baker', role: 'execution_trader', codes: false, set_at: '2026-12-01T21:36:52Z', story_at: '07:45' }
export const BEN: Person = { name: 'Ben Okoye', role: 'engineer', codes: true, set_at: '2026-12-01T21:36:52Z' }

export const DAYS: DayInfo[] = [
  {
    name: 'practice',
    about: 'The practice morning: the 22 sample files as they arrived, every market judged at one time',
    trading_date: '2026-11-04',
    has_run: true,
    sample: true,
  },
  { name: 'best_case', about: 'A clean morning. The agent has almost nothing to do', trading_date: '2026-11-04', has_run: false, sample: true },
  { name: 'live', about: null, trading_date: '2026-11-05', has_run: true, sample: false },
]

/** The desk in sandbox mode, on the practice day, with three saved people. */
export const aMeta = (meta: Partial<Meta> = {}): Meta => ({
  app: 'desk-dashboard',
  mode: 'sandbox',
  day: 'practice',
  days: DAYS,
  states: ['completed', 'discrepancy', 'known_explanation', 'not_yet_due', 'not_applicable', 'missing_evidence', 'technical_failure'],
  owners: ['Broker', 'ATI', 'Platform Support', 'Execution desk'],
  roles: ROLES,
  people: [ANA, TOM, BEN],
  card: { owner: '', deputy: '', ready_by: '', if_late: '', delivered_to: 'The pre-market app, under Today; in production, the desk\'s own tool' },
  limits: [],
  agent_stage: { enabled: true, reason: null },
  sandbox: { made_at: '2026-12-01T21:30:00Z' },
  problems: [],
  ...meta,
})

/** The desk on the real record: no sandbox copy. */
export const aRealMeta = (meta: Partial<Meta> = {}): Meta => aMeta({ mode: 'real', sandbox: null, ...meta })
