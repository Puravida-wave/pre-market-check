import type { ActivityEvent, Setting } from '../../shared/api/types'
import type { Facts } from '../happened'
import { real } from './real'

// The practice morning at 07:45, as the server really sent it (see real.ts): the rows of the client's files and one item for each thing a check judged.
// Nothing here is typed by hand, so the tests read what a real engine run gives, and a change in the engine shows up as a failing test.

export const markets = real.run.checks.markets

export const checks = real.run.checks.checks

/** The practice morning's run at 07:45: the checks have run, with no limit set, and nothing else has. */
export const practiceRun = (patch: Partial<typeof real.run.checks> = {}): typeof real.run.checks => ({ ...real.run.checks, ...patch })

export const event = (seq: number, text: string, patch: Partial<ActivityEvent> = {}): ActivityEvent => ({
  seq, ts: `2026-11-04T07:50:${String(seq).padStart(2, '0')}Z`, source: 'hook', actor: 'Claude Code', kind: 'command', text, detail: null, blocked: false, scenario: 'practice', ...patch,
})

/** What the screens hold on the practice day before anything has been done. */
export function practiceFacts(patch: Partial<Facts> = {}): Facts {
  return {
    day: 'practice', run: null, clock: '07:45', taskClock: '07:45', settings: null, helpers: null, ready: null, desk: null, activity: [], agent: null,
    card: {}, handover: null, answerKey: null, schedule: null, ...patch,
  }
}

/** A setting of the desk as the server sends it, with the value and the name a test gives it: the story time is the server's own for that setting. */
function setting(key: string, value: number | null, by: string): Setting {
  const set = real.settings.set.find((s) => s.key === key)!
  const empty = real.settings.empty.find((s) => s.key === key)!
  return value === null ? empty : { ...set, value, set_by: by }
}

/** The setting of chapter 2: when the system checks a broker again, in minutes, with the name of whoever chose it. */
export const recheckSetting = (value: number | null, by = 'Ana Ruiz'): Setting => setting('recheck.borrow_broker_side', value, by)

export const borrowLimit = (value: number | null, by = 'Ana Ruiz'): Setting => setting('borrow.min_approval_ratio', value, by)
