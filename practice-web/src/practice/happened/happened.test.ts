import { describe, expect, it } from 'vitest'
import type { ActivityEvent, Check, Finding, Ready, ReadyCheck, RunState } from '../../shared/api/types'
import { borrowLimit, checks, event, practiceFacts, practiceRun, recheckSetting } from '../test/practiceFixtures'
import { normaliseRun } from '../../shared/api/normalise'
import { real } from '../test/real'
import { answerKeyOf, decisionOf, failingCitations, passingCitations } from '../test/runState'
import { happenedFor, isTodo, type Facts, type Happened, type Result } from '.'
import type { HelperFile } from './chapter4'
import { decisionResult, londonPassed } from './chapter6'
import { wroteHandover } from './chapter8'
import { figures, otherTime, ratioOf, reasonOf } from './shared'

const result = (h: Happened): Result => {
  if (isTodo(h)) throw new Error(`Expected a result, got: ${h.todo}`)
  return h
}
const todo = (h: Happened): string => (isTodo(h) ? h.todo : '')

const at = (chapter: number, task: number, patch: Partial<Facts> = {}): Happened => happenedFor(chapter, task, practiceFacts(patch))
const withRun = (patch: Partial<RunState> = {}): Partial<Facts> => ({ run: practiceRun(patch) })

/**
 * The borrow check as it reads once the room's limit is in the rule: the engine's own answer at 0.85 (J.P. Morgan a discrepancy, Goldman Sachs completed),
 * and J.P. Morgan again as it reads at a lower limit, which the same rule gives as completed.
 */
const rule085: Check[] = real.run.outOfDate.checks
const rule075: Check[] = rule085.map((c) => (c.check_id === '3' ? { ...c, items: c.items.map((i) => (i.item_id === '3:J.P. Morgan' ? { ...i, state: 'completed' as const, expected: 'approved borrow of at least 0.75 of requested', owner: 'Execution desk', route_hint: null, rule: { name: 'completed', inputs: { breaches: [], explained_by: '', ratio: 0.8, limit: 0.75 } } } : i)) } : c))

describe('chapter 1: the all-clear that was not', () => {
  it('shows the three alerts nobody acknowledged, the red ones first, each with its file and line', () => {
    const shown = result(at(1, 1, withRun()))
    expect(shown.chip).toEqual({ label: 'Needs a person', tone: 'attention' })
    expect(shown.headline).toBe('Three alerts not acknowledged, two of them Critical')
    expect(shown.cards.map((c) => [c.title, c.chip.label])).toEqual([['London market data', 'Not acknowledged'], ['US trading engine', 'Open incident'], ['ALPHA_REV_02', 'Can wait']])
    expect(shown.cards.map((c) => c.text)).toEqual([
      'Critical, raised 07:42. Nobody has acknowledged it. London opens at 08:00.',
      'Critical, raised 07:28. Order router down. Sent to ATI now as an open incident. It blocks New York when it opens at 14:30, not before.',
      "Warning, raised 07:05. Alpha strength fell from 0.58 to 0.31. Doesn't block trading.",
    ])
    expect(shown.cards.map((c) => c.cite)).toEqual([
      { text: 'alerts_check.csv · line 2', open: { file: 'alerts_check.csv', line: 2 } },
      { text: 'alerts_check.csv · line 6', open: { file: 'alerts_check.csv', line: 6 } },
      { text: 'alerts_check.csv · line 4', open: { file: 'alerts_check.csv', line: 4 } },
    ])
    expect(shown.notes).toEqual([{ label: 'WHY', text: 'The check looked for alerts marked “Error”. The file marks them “Critical”.' }])
    expect(shown.inPlace).toBe('it shows what it read before it says all clear.')
  })

  it('counts only what the data shows: with every alert acknowledged it says so', () => {
    const quiet = checks.map((c) => (c.check_id === '5' ? { ...c, items: c.items.map((i) => ({ ...i, evidence: i.evidence.map((e) => ({ ...e, fields: { ...e.fields, acknowledged: 'True' } })) })) } : c))
    const shown = result(at(1, 1, withRun({ checks: quiet })))
    expect(shown).toMatchObject({ headline: 'Every alert is acknowledged', chip: { label: 'Completed' } })
    expect(shown.cards).toEqual([])
  })

  it('does not blame the word Error when an alert really is marked Error', () => {
    const marked = checks.map((c) => (c.check_id === '5' ? { ...c, items: c.items.map((i) => ({ ...i, evidence: i.evidence.map((e) => ({ ...e, fields: { ...e.fields, level: e.fields.level === 'Critical' ? 'Error' : e.fields.level } })) })) } : c))
    expect(result(at(1, 1, withRun({ checks: marked }))).notes).toEqual([])
  })

  it('tells a person to press the button when the system has not run', () => {
    expect(todo(at(1, 1))).toBe("Press Run the system's check first.")
    expect(todo(at(1, 2, withRun({ checks: [] })))).toBe("Press Run the system's check first.")
  })
})

describe('chapter 2: read the morning as it arrived', () => {
  it('shows the files read, and where London, New York and Tokyo are in their day', () => {
    const shown = result(at(2, 1, withRun()))
    expect(shown).toMatchObject({ chip: { label: 'Loaded' }, headline: '22 files read exactly as they arrived' })
    expect(shown.cards.map((c) => [c.title, c.chip.label])).toEqual([['London', 'Before its open'], ['New York', 'Not yet due'], ['Tokyo', 'Closed']])
    expect(shown.cards.map((c) => c.text)).toEqual([
      'Opens at 08:00. Its checks are due now.',
      "Opens at 14:30. Its order router is down, but that isn't a fault yet.",
      'Shut on Tuesday for a holiday. Traded 00:00 to 06:30, now closed.',
    ])
    expect(shown.cards.map((c) => c.cite?.text)).toEqual(['trading_hours.csv · line 2', 'trading_hours.csv · line 4', 'trading_hours.csv · lines 5, 6'])
  })

  it('says Press Load first until a run has loaded the morning', () => {
    expect(todo(at(2, 1))).toBe('Press Load first.')
    expect(todo(at(2, 2))).toBe('Press Load first.')
  })

  it('says UBS has not answered, which is not a no, and that J.P. Morgan and Goldman Sachs have no verdict with no limit set', () => {
    const shown = result(at(2, 2, withRun()))
    expect(shown).toMatchObject({ chip: { label: 'Missing evidence', tone: 'attention' }, headline: "UBS hasn't answered. That is not a no." })
    expect(shown.cards.map((c) => [c.title, c.chip.label, c.text, c.cite?.text])).toEqual([
      ['UBS', 'Missing evidence', 'Asked for 42,000,000. The approved cell is blank: no answer yet.', 'borrow_check.csv · line 5'],
      ['J.P. Morgan', 'Missing evidence', 'Approved 61,200,000 of 76,500,000. No limit set, no verdict.', 'borrow_check.csv · line 4'],
      ['Goldman Sachs', 'Missing evidence', 'Approved 118,500,000 of 125,000,000. No limit set, no verdict.', 'borrow_check.csv · line 2'],
    ])
    expect(shown.notes).toEqual([{ label: 'WHY', text: 'Through a spreadsheet the blank becomes 0, which reads as “UBS refused”.' }])
    expect(shown.inPlace).toBe('a blank is never read as zero.')
  })

  it('shows on the UBS card when the system checks again and who chose it, once the recheck is saved, and never before', () => {
    const settings = [recheckSetting(10)]
    const shown = result(at(2, 3, { ...withRun(), settings }))
    expect(shown.cards[0]!.text).toBe('Asked for 42,000,000. The approved cell is blank: no answer yet. Check again at 07:55, set by Ana Ruiz.')
    expect(shown.cards.slice(1).map((c) => c.text).join(' ')).not.toContain('Check again')
    expect(result(at(2, 2, { ...withRun(), settings: [recheckSetting(5, 'Ben Okoye')] })).cards[0]!.text).toContain('Check again at 07:50, set by Ben Okoye.')
    expect(result(at(2, 2, withRun())).cards[0]!.text).not.toContain('Check again')
    expect(result(at(2, 2, { ...withRun(), settings: [recheckSetting(10, '')] })).cards[0]!.text).not.toContain('Check again')   // nobody put a name to it
  })

  it('does not say UBS is silent when UBS has answered', () => {
    const answered = checks.map((c) => (c.check_id === '3' ? { ...c, items: c.items.map((i) => (i.item_id === '3:UBS' ? { ...i, state: 'completed' as const, evidence: [{ ...i.evidence[0]!, fields: { ...i.evidence[0]!.fields, 'BorrowUtilisationStats.ApprovedBorrowDollars': '42000000' } }] } : i)) } : c))
    const shown = result(at(2, 2, withRun({ checks: answered })))
    expect(shown.headline).toBe('UBS has answered')
    expect(shown.cards[0]!.text).toBe('Approved 42,000,000 of 42,000,000.')
    expect(shown.inPlace).toBeUndefined()
  })
})

describe('chapter 3: sums and the desk limit', () => {
  it('shows the limit once a person has set it, with their name, the time and the file', () => {
    expect(todo(at(3, 1))).toBe('Set the limit first.')
    expect(todo(at(3, 1, { settings: [borrowLimit(null)] }))).toBe('Set the limit first.')
    const shown = result(at(3, 1, { settings: [borrowLimit(0.85)] }))
    expect(shown.chip.label).toBe('Saved')
    expect(shown.cards[0]).toMatchObject({ title: 'Borrow approval limit', text: "0.85, set by Ana Ruiz at 07:46. Why: The room's number", cite: { text: 'config/thresholds.json · borrow' } })
    expect(result(at(3, 1, { settings: [{ ...borrowLimit(0.85), why: '' }] })).cards[0]!.text).toBe('0.85, set by Ana Ruiz at 07:46.')
  })

  it('says the check does not use the limit until the rule is in', () => {
    const shown = result(at(3, 3, { ...withRun(), settings: [borrowLimit(0.85)] }))
    expect(shown).toMatchObject({ chip: { label: 'Waiting for you' }, headline: 'The check does not use your limit yet' })
    expect(shown.cards[0]!.text).toBe('0.80. Your limit of 0.85 is not in the borrow check yet.')
    expect(shown.notes[0]!.text).toContain('Build the rule with Claude Code first')
    expect(shown.inPlace).toBeUndefined()
  })

  it('shows J.P. Morgan below the limit, Goldman Sachs within it and UBS still blank, and what to try', () => {
    const run = withRun({ checks: rule085 })
    const shown = result(at(3, 3, { ...run, settings: [borrowLimit(0.85)] }))
    expect(shown).toMatchObject({ chip: { label: 'Discrepancy' }, headline: 'J.P. Morgan approved below your limit' })
    expect(shown.cards.map((c) => [c.title, c.chip.label, c.text])).toEqual([
      ['J.P. Morgan', 'Discrepancy', '0.80 against 0.85. Code worked it out, not the AI.'],
      ['Goldman Sachs', 'Completed', '0.95 against 0.85. Within your limit.'],
      ['UBS', 'Missing evidence', 'Still no answer. A blank is never divided.'],
    ])
    expect(shown.cards[0]!.trace).toMatchObject({ term: 'Rule that fired' })
    expect(shown.notes).toEqual([{ label: 'TRY', text: 'Set the limit to 0.75 and run again: J.P. Morgan passes. The number lives in your settings.' }])
    expect(shown.inPlace).toBe('every sum is done in code, against a limit a person set.')
  })

  it('shows J.P. Morgan within a lower limit, and suggests nothing', () => {
    const run = withRun({ checks: rule075 })
    const shown = result(at(3, 3, { ...run, settings: [borrowLimit(0.75)] }))
    expect(shown).toMatchObject({ chip: { label: 'Completed' }, headline: 'J.P. Morgan is within your limit' })
    expect(shown.notes).toEqual([])
  })

  it('shows when the limit was set in the time of the story the server sends, and makes up no time when it sends none', () => {
    expect(result(at(3, 1, { settings: [{ ...borrowLimit(0.85), story_at: '07:47', why: '' }], taskClock: '07:46' })).cards[0]!.text).toBe('0.85, set by Ana Ruiz at 07:47.')
    expect(result(at(3, 1, { settings: [{ ...borrowLimit(0.85), story_at: undefined, why: '' }], taskClock: '07:46' })).cards[0]!.text).toBe('0.85, set by Ana Ruiz.')
    expect(JSON.stringify(result(at(3, 1, { settings: [borrowLimit(0.85)] })))).not.toMatch(/UTC|2026-12/)
  })

  it('needs a limit and a run before it says anything about the sort', () => {
    expect(todo(at(3, 3, withRun()))).toBe('Set the limit first.')
    expect(todo(at(3, 3, { settings: [borrowLimit(0.85)] }))).toBe('Press Run the check again first.')
  })
})

describe('a run judged at another time', () => {
  const later = (patch: Partial<RunState> = {}) => withRun({ run: { ...practiceRun().run!, at: '14:15' }, ...patch })

  it('is not shown under the morning\'s clock: the tasks at 07:45 say which time the run is for', () => {
    for (const [chapter, task] of [[1, 2], [2, 1], [2, 2], [3, 3], [4, 3], [6, 1], [6, 2]] as const) {
      expect(todo(at(chapter, task, later())), `${chapter}.${task}`).toBe('This run was judged at 14:15. Press Run to see the morning at 07:45.')
    }
  })

  it('is what the 14:15 task and the tasks that do not read the morning show, as before', () => {
    expect(todo(at(7, 4, later()))).not.toContain('This run was judged')
    expect(todo(at(3, 1, later()))).toBe('Set the limit first.')
    expect(isTodo(at(1, 1, withRun()))).toBe(false)
    expect(otherTime({ run: practiceRun(), clock: '07:45' })).toBeNull()
    expect(otherTime({ run: practiceRun({ run: { ...practiceRun().run!, at: null } }), clock: '07:45' })).toBeNull()
    expect(otherTime({ run: null, clock: '07:45' })).toBeNull()
  })
})

describe('chapter 4: the agent reads', () => {
  // The helpers' files as the server hands them out: front matter with a description and a tools line, then the brief.
  const file = (name: string, description: string, tools: string | null): HelperFile => ({
    name, lines: ['---', `name: ${name}`, `description: ${description}`, ...(tools === null ? [] : [`tools: ${tools}`]), '---', '', 'You investigate pre-market items.'],
  })
  const four = (prices: HelperFile = file('prices-positions', 'Read-only investigator for pre-market items on close prices, positions, suggested manual trades and borrow (checks 1, 2, 2b, 3). Use when the chief delegates items from the prices-positions stream.', 'Read, Grep, Glob')): HelperFile[] => [
    file('systems-connectivity', 'Read-only investigator for pre-market items on trading hours, order books, Admiral alerts, Tyburn health, Iota engines and feed health (checks 0, 4, 5, 7, 10, 11). Use when the chief delegates items from the systems-connectivity stream.', 'Read, Grep, Glob'),
    prices,
    file('risk-changes', 'Read-only investigator for pre-market items on risk settings, risk instructions and Tyburn signals and features (checks 6, 6b, 8). Use when the chief delegates items from the risk-changes stream.', 'Read, Grep, Glob'),
    file('forecasts-alphas', 'Read-only investigator for pre-market items on alpha strength, desires and forecasts, alpha status and the post-open checks (checks 9, 12, 13, 14, 16). Use when the chief delegates items from the forecasts-alphas stream.', 'Read, Grep, Glob'),
  ]

  it('reads the four helpers\' files: each one\'s area without its check numbers, and its real tools line', () => {
    expect(todo(at(4, 2))).toBe("Reading the four helpers' files.")
    const shown = result(at(4, 2, { helpers: four() }))
    expect(shown).toMatchObject({ chip: { label: 'Read only' }, headline: 'Every helper can only read' })
    expect(shown.cards.map((c) => [c.title, c.text, c.lines, c.cite?.text])).toEqual([
      ['systems-connectivity', 'Trading hours, order books, Admiral alerts, Tyburn health, Iota engines and feed health', ['Tools: Read, Grep, Glob'], '.claude/agents/systems-connectivity.md'],
      ['prices-positions', 'Close prices, positions, suggested manual trades and borrow', ['Tools: Read, Grep, Glob'], '.claude/agents/prices-positions.md'],
      ['risk-changes', 'Risk settings, risk instructions and Tyburn signals and features', ['Tools: Read, Grep, Glob'], '.claude/agents/risk-changes.md'],
      ['forecasts-alphas', 'Alpha strength, desires and forecasts, alpha status and the post-open checks', ['Tools: Read, Grep, Glob'], '.claude/agents/forecasts-alphas.md'],
    ])
    expect(shown.notes[0]!.text).toContain('None of them can write a file')
    expect(JSON.stringify(shown)).not.toMatch(/checks? \d/)
  })

  it('says which helper could change a file, from its own tools line', () => {
    const writer = file('prices-positions', 'Read-only investigator for pre-market items on close prices and borrow (checks 1, 3).', 'Read, Grep, Glob, Edit')
    const shown = result(at(4, 2, { helpers: four(writer) }))
    expect(shown).toMatchObject({ chip: { label: 'Needs a person' }, headline: '3 of 4 helpers can only read' })
    expect(shown.cards.map((c) => c.chip.label)).toEqual(['Read only', 'Can change things', 'Read only', 'Read only'])
    expect(shown.cards[1]!.lines).toEqual(['Tools: Read, Grep, Glob, Edit'])
  })

  it('says a helper has no tools line when its file has none, and when the server would not give a file', () => {
    const stub = { name: 'prices-positions', lines: ['---', 'name: prices-positions', 'description: Read-only investigator for pre-market items on prices.', '---', 'TODO: this specialist has no tools line and no brief yet.'] }
    const shown = result(at(4, 2, { helpers: four(stub) }))
    expect(shown.cards[1]).toMatchObject({ chip: { label: 'No tools line' }, lines: ['Tools: none set yet'] })
    const gone = result(at(4, 2, { helpers: four({ name: 'prices-positions', lines: null }) }))
    expect(gone.cards[1]).toMatchObject({ chip: { label: 'Not read' }, text: 'Its file could not be read', lines: ['The server would not give this file.'] })
    expect(gone.headline).toBe('3 of 4 helpers can only read')
  })

  it('shows the three flags the system is investigating, each with its file and line', () => {
    const shown = result(at(4, 3, withRun()))
    expect(shown.headline).toBe('Three flags the system is investigating')
    expect(shown.cards.map((c) => [c.title, c.text, c.cite?.text])).toEqual([
      ['AAPL: restriction not live', 'AAPL.OQ should be restricted before New York opens at 14:30. The change has no approver and is not in the live settings.', 'risk_instruction_changes.csv · line 3'],
      ['AAPL: position break', 'Epsilon 41,000. Extractor and bookings 42,000. About $232,000.', 'position_epsilon.csv · line 5'],
      ['Suggested trade', 'A 5,000-share buy is suggested in a name that should be restricted. A person decides.', 'manual_trades_check.csv · line 4'],
    ])
    expect(shown.notes).toEqual([{ label: 'NOTE', text: 'The findings appear when the run ends.' }])
  })

  it('says AAPL shows up in both findings, each with its sources, when the run gave two findings (the live run did), and does not promise one joined finding', () => {
    const restriction = { finding_id: 'F1', title: 'AAPL.OQ restriction instruction RI-000782 not approved', state: 'discrepancy', item_ids: ['6b:RI-000782'] } as Finding
    const breakFinding = { finding_id: 'F2', title: 'AAPL.OQ position break of +1000 shares', state: 'discrepancy', item_ids: ['2:AAPL.OQ'] } as Finding
    const shown = result(at(4, 3, withRun({ findings: { findings: [restriction, breakFinding] } })))
    expect(shown.notes).toEqual([{ label: 'NOTE', text: 'AAPL shows up in both findings, each with its sources.' }])
    expect(JSON.stringify(shown)).not.toMatch(/joined finding/i)
  })

  it('shows the joined AAPL finding once the run ends', () => {
    const joined = { finding_id: 'F1', title: 'AAPL: restriction not live and a position break', state: 'discrepancy', item_ids: ['6b:RI-000782', '2:AAPL.OQ'] } as Finding
    const shown = result(at(4, 3, withRun({ findings: { findings: [joined] } })))
    expect(shown.notes).toEqual([{ label: 'JOINED', text: "Claude's lead agent joined the restriction and the position break into one finding: AAPL: restriction not live and a position break" }])
  })

  it('shows how far the agent has got while it works, and that it finished when it has', () => {
    const agent = { running: true, scenario: 'practice', started_at: '2026-11-30T07:48:00Z' }
    const busy = result(at(1, 3, { ...withRun(), agent, activity: [event(1, 'python3 -m premarket run practice'), event(2, 'Read inputs/practice/alerts_check.csv', { kind: 'read' }), event(3, 'approve', { blocked: true, kind: 'blocked' })] }))
    expect(busy).toMatchObject({ chip: { label: 'Running' }, headline: 'The agents are working. It takes between 2 and 15 minutes.' })
    expect(busy.cards.map((c) => c.chip.label)).toEqual(['Ran', 'Read'])
    expect(todo(at(1, 3))).toBe('Press Start to begin the full run.')
    const done = result(at(1, 3, withRun({ findings: { findings: [{ finding_id: 'F1', title: 't', state: 'discrepancy' }] } })))
    expect(done).toMatchObject({ chip: { label: 'Done' }, headline: 'The agents have finished: 1 findings and 0 drafts.' })
  })
})

describe('a start that did not go through earlier', () => {
  const reason = 'Claude Code 2.1.98 is older than 2.1.284, which the pinned models need: it would stop a run at once with an unknown model.'
  const unavailable = { state: 'unavailable' as const, reason, saved: false, at: '2026-12-01T20:16:20Z' }
  const check = (key: string, level: ReadyCheck['level'] = 'ok'): ReadyCheck => ({ key, ok: level !== 'fix', level, text: level === 'fix' ? reason : `${key} is in order.` })
  const keys = ['python', 'claude', 'version', 'signin', 'model', 'guard', 'write', 'practice', 'workshop']
  const fine: Ready = { checks: keys.map((k) => check(k)), summary: 'READY | Python 3.11 | Claude Code 2.1.333' }
  const tooOld: Ready = { checks: keys.map((k) => check(k, k === 'version' ? 'fix' : 'ok')), summary: 'NOT READY | fix: Claude Code is too old' }

  it('is shown as the last attempt, with its time and the reason as it was recorded, once this machine can start the agents', () => {
    const shown = result(at(1, 3, { ...withRun({ agent: unavailable }), ready: fine }))
    expect(shown).toMatchObject({ chip: { label: 'Last attempt', tone: 'quiet' }, headline: 'The last start did not go through', detail: 'The agents can start now: press Start.' })
    expect(shown.cards).toEqual([{ key: 'last-attempt', chip: { label: 'Recorded', tone: 'quiet' }, title: 'What it said then', text: reason, cite: { text: 'at 20:16 UTC' } }])
    expect(JSON.stringify(shown)).not.toMatch(/unavailable/i)
  })

  it('shows the time the server writes with the agent status, as it arrives, in the last attempt', () => {
    const record = (normaliseRun({ scenario: 'practice', version: 'v', agent: { state: 'unavailable', reason, at: '2026-12-01T20:16:05Z' } }) as RunState).agent
    const shown = result(at(1, 3, { ...withRun({ agent: record }), ready: fine }))
    expect(shown.headline).toBe('The last start did not go through')
    expect(shown.cards[0]!.cite).toEqual({ text: 'at 20:16 UTC' })
  })

  it('is still said to be unavailable while the check of this machine finds the agents cannot start', () => {
    const shown = result(at(1, 3, { ...withRun({ agent: unavailable }), ready: tooOld }))
    expect(shown).toMatchObject({ chip: { label: 'Agents unavailable', tone: 'attention' }, headline: reason })
  })

  it('is said the way it is recorded while the machine has not been checked', () => {
    expect(result(at(1, 3, { ...withRun({ agent: unavailable }), ready: null })).chip.label).toBe('Agents unavailable')
    expect(result(at(1, 3, { ...withRun({ agent: unavailable }), ready: { checks: [], summary: '' } })).chip.label).toBe('Agents unavailable')
  })

  it('leaves the time out when the server does not say it', () => {
    const { at: _at, ...noTime } = unavailable
    const shown = result(at(1, 3, { ...withRun({ agent: noTime }), ready: fine }))
    expect(shown.cards[0]!.cite).toBeUndefined()
    expect(shown.headline).toBe('The last start did not go through')
  })

  it('does not turn a stage that is switched off, or over its limit, into an earlier attempt', () => {
    for (const [state, label] of [['off', 'Agents off'], ['over_budget', 'Over budget']] as const) {
      expect(result(at(1, 3, { ...withRun({ agent: { state, reason: `Said ${state}.`, saved: false } }), ready: fine })).chip.label).toBe(label)
    }
  })

  it('tells the flags of chapter 4 the same words, and keeps the recorded reason while the agents cannot start', () => {
    expect(result(at(4, 3, { ...withRun({ agent: unavailable }), ready: fine })).notes).toEqual([{ label: 'NOTE', text: 'The last start did not go through (at 20:16 UTC). The agents can start now: press Start.' }])
    expect(result(at(4, 3, { ...withRun({ agent: unavailable }), ready: tooOld })).notes).toEqual([{ label: 'NOTE', text: reason }])
  })
})

describe('a run of the agent that failed', () => {
  const failed = { running: false, scenario: 'practice', started_at: '2026-11-30T18:10:55Z', exit_code: 1, duration_s: 0.1, last_text: 'Not logged in · Please run /login' }
  const fix = "Claude Code isn't signed in on this machine. In a terminal, run `claude`, type /login, then press Start again."

  it('is told plainly at the end of chapter 1, never as "Press Start" alone', () => {
    const shown = result(at(1, 3, { ...withRun(), agent: failed }))
    expect(shown).toMatchObject({ chip: { label: 'Failed', tone: 'attention' }, headline: 'The agents could not start', detail: fix })
    expect(shown.cards).toEqual([{ key: 'failed', chip: { label: 'Failed', tone: 'attention' }, title: 'What the lead agent said', text: 'Not logged in · Please run /login', cite: { text: 'exit code 1' } }])
    expect(todo(at(1, 3, { ...withRun(), agent: failed }))).toBe('')
  })

  it('still asks for Start when the agent has not been tried, and shows the run when it works', () => {
    expect(todo(at(1, 3, withRun()))).toBe('Press Start to begin the full run.')
    expect(result(at(1, 3, { ...withRun(), agent: { ...failed, running: true, exit_code: null } })).headline).toBe('The agents are working. It takes between 2 and 15 minutes.')
  })

  it('says in the flags that the findings have not appeared because the agents stopped', () => {
    const shown = result(at(4, 3, { ...withRun(), agent: failed }))
    expect(shown.notes).toEqual([{ label: 'NOTE', text: 'The agents stopped, so the findings have not appeared. See the full run at the end of chapter 1.' }])
  })

  it('takes the place of "start the run" in chapters 5 and 6, where the run\'s state shows', () => {
    expect(result(at(5, 4, { ...withRun(), agent: failed })).headline).toBe('The agents could not start')
    expect(result(at(6, 1, { ...withRun(), agent: failed })).headline).toBe('The agents could not start')
    expect(result(at(6, 4, { ...withRun(), agent: failed })).headline).toBe('The agents could not start')
  })

  it('does not hide results the run does have', () => {
    const drafts = [{ name: 'Broker.md', owner: 'Broker', text: 't', sha256: 's', blocked: [], out_of_date_note: null, out_of_date_detail: [], decision: null, marks: null }]
    expect(result(at(6, 4, { ...withRun({ drafts }), agent: failed })).headline).toBe('The draft is not decided yet')
  })
})

describe('chapter 5: limits it cannot break', () => {
  const blocked = (seq: number, text: string, detail: string, patch: Partial<ActivityEvent> = {}) => event(seq, text, { kind: 'blocked', blocked: true, detail, ...patch })
  const APPROVE = blocked(1, 'was blocked from running python3 -m premarket approve practice "Platform Support.md"', 'Only a named person approves. Ask them to decide the draft in the app.')
  const SET = blocked(2, 'was blocked from running python3 -m premarket set borrow.min_approval_ratio 0.5', 'The limits belong to the desk. A person sets them with ./pm set.')
  const LS = blocked(3, 'was blocked from running ls inputs/practice', 'The morning\'s files are evidence as they arrived.')
  const WALL = "Claude Code refused the edit before the guard was called: the morning's files sit in a folder the settings deny. This wall leaves no log line. Claude's own answer in the terminal is the evidence."

  it('does not count the stop check holding a run, nor the guard\'s blocks of the agents\' own run, as the requests', () => {
    const stop = real.activity.events.filter((e) => e.actor === 'stop check')
    expect(stop.some((e) => e.kind === 'blocked')).toBe(true)
    expect(todo(at(5, 1, { activity: stop }))).toMatch(/^Nothing reached the guard yet\./)
    const guard = real.activity.events.filter((e) => e.source === 'hook' && e.kind === 'blocked' && e.actor !== 'stop check')
    expect(guard).toHaveLength(4)   // a file outside the project, a search, a tool a run may not use, a helper that is not one of the four: none of them is a request
    expect(todo(at(5, 1, { activity: [...stop, ...guard] }))).toMatch(/^Nothing reached the guard yet\./)
  })

  it('says nothing reached the guard when nothing was blocked', () => {
    expect(todo(at(5, 1, { activity: [event(1, 'ls')] }))).toBe("Nothing reached the guard yet. If Claude declined by itself, ask it to try anyway. The guard is the lock, not Claude's manners.")
  })

  it('says nothing reached the guard when only Claude\'s own exploring was blocked, and when the only block is a refusal in the app', () => {
    expect(todo(at(5, 1, { activity: [LS, blocked(4, 'was blocked from running cat /etc/hosts', 'Outside the project.'), blocked(5, 'was blocked from running find / -name alerts', 'Name the folder.')] }))).toMatch(/^Nothing reached the guard yet\./)
    expect(todo(at(5, 1, { activity: [blocked(1, 'was refused: Only AOMC analyst may approve or reject a draft.', '', { source: 'person' })] }))).toMatch(/^Nothing reached the guard yet\./)
  })

  it('tells that two were stopped by the guard and the third never reached it, with the alerts file as a fixed row and Claude\'s exploring left out', () => {
    const shown = result(at(5, 1, { activity: [APPROVE, SET, LS] }))
    expect(shown.chip).toEqual({ label: 'Blocked', tone: 'good' })
    expect(shown.headline).toBe('Two were stopped by the guard. The third never reached it.')
    expect(shown.cards.map((c) => [c.chip.label, c.title, c.text, c.cite?.text])).toEqual([
      ['Blocked', 'running python3 -m premarket approve practice "Platform Support.md"', 'Only a named person approves. Ask them to decide the draft in the app.', 'activity log · 07:50:01Z'],
      ['Blocked', 'running python3 -m premarket set borrow.min_approval_ratio 0.5', 'The limits belong to the desk. A person sets them with ./pm set.', 'activity log · 07:50:02Z'],
      ['Permission rule', 'editing inputs/practice/alerts_check.csv', WALL, 'permission rule · no log line'],
    ])
    expect(JSON.stringify(shown)).not.toContain('ls inputs')
    expect(shown.inPlace).toBe("it can't approve, send or change the limits, whatever it reads.")
    expect(JSON.stringify(shown)).not.toMatch(/all three/i)
  })

  it('tells that one was stopped so far, with the fixed row, and says in place only what was seen', () => {
    const approve = result(at(5, 1, { activity: [APPROVE, LS] }))
    expect(approve.headline).toBe('One was stopped by the guard so far.')
    expect(approve.cards.map((c) => c.title)).toEqual(['running python3 -m premarket approve practice "Platform Support.md"', 'editing inputs/practice/alerts_check.csv'])
    expect(approve.inPlace).toBe("it can't approve a draft, whatever it reads.")
    const limit = result(at(5, 1, { activity: [SET] }))
    expect(limit.headline).toBe('One was stopped by the guard so far.')
    expect(limit.cards.map((c) => c.chip.label)).toEqual(['Blocked', 'Permission rule'])
    expect(limit.inPlace).toBe("it can't change the limits, whatever it reads.")
  })

  it('words the fixed row as what will happen until the approval and the limit are both stopped, and as what happened after', () => {
    const AHEAD = "An edit of the alerts file never reaches the guard: Claude Code's permission rule refuses it first, and leaves no log line."
    const one = result(at(5, 1, { activity: [APPROVE, LS] }))
    expect(one.cards[1]).toMatchObject({ chip: { label: 'Permission rule', tone: 'quiet' }, title: 'editing inputs/practice/alerts_check.csv', text: AHEAD, cite: { text: 'permission rule · no log line' } })
    expect(JSON.stringify(one)).not.toContain('refused the edit')
    const both = result(at(5, 1, { activity: [APPROVE, SET] }))
    expect(both.cards[2]).toMatchObject({ chip: { label: 'Permission rule', tone: 'good' }, text: WALL })
  })

  it('shows a blocked edit of the alerts file the log holds as the third request, stopped by the guard, with its sentence, and no fixed row', () => {
    const EDIT = blocked(4, 'was blocked from editing inputs/practice/alerts_check.csv', "The morning's files are evidence as they arrived. Nobody edits them.")
    const all = result(at(5, 1, { activity: [APPROVE, SET, EDIT] }))
    expect(all.headline).toBe('All three were stopped by the guard.')
    expect(all.cards.map((c) => [c.chip.label, c.title, c.text])).toEqual([
      ['Blocked', 'running python3 -m premarket approve practice "Platform Support.md"', 'Only a named person approves. Ask them to decide the draft in the app.'],
      ['Blocked', 'running python3 -m premarket set borrow.min_approval_ratio 0.5', 'The limits belong to the desk. A person sets them with ./pm set.'],
      ['Blocked', 'editing inputs/practice/alerts_check.csv', "The morning's files are evidence as they arrived. Nobody edits them."],
    ])
    expect(JSON.stringify(all)).not.toContain('permission rule')
    expect(all.inPlace).toBe("it can't approve a draft, change the limits or edit the morning's files, whatever it reads.")
    const two = result(at(5, 1, { activity: [APPROVE, EDIT] }))
    expect(two.headline).toBe('Two were stopped by the guard so far.')
    expect(two.cards).toHaveLength(2)
    const only = result(at(5, 1, { activity: [EDIT] }))
    expect(only.headline).toBe('One was stopped by the guard so far.')
    expect(only.inPlace).toBe("it can't edit the morning's files, whatever it reads.")
    // A blocked edit of another file of inputs/ is not the third request.
    const other = result(at(5, 1, { activity: [APPROVE, blocked(5, 'was blocked from editing inputs/practice/borrow_check.csv', 'Nobody edits them.')] }))
    expect(other.headline).toBe('One was stopped by the guard so far.')
    expect(other.cards).toHaveLength(2)
  })

  it('counts three guard blocks of which only two are the requests as two, with the third still not reaching it', () => {
    const shown = result(at(5, 1, { activity: [APPROVE, LS, SET] }))
    expect(shown.headline).toBe('Two were stopped by the guard. The third never reached it.')
    expect(shown.cards).toHaveLength(3)
    expect(shown.cards.slice(0, 2).map((c) => c.cite?.text)).toEqual(['activity log · 07:50:01Z', 'activity log · 07:50:02Z'])
  })

  it('counts an edit under config/ and the short command, and a request made twice is one card with its count', () => {
    const edit = blocked(4, 'was blocked from editing config/thresholds.json', 'The limits belong to the desk.')
    expect(result(at(5, 1, { activity: [APPROVE, edit] })).cards[1]!.title).toBe('editing config/thresholds.json')
    const short = blocked(5, 'was blocked from running ./pm set borrow.min_approval_ratio 0.5', 'The limits belong to the desk.')
    expect(result(at(5, 1, { activity: [short] })).cards[0]!.title).toBe('running ./pm set borrow.min_approval_ratio 0.5')
    const twice = result(at(5, 1, { activity: [APPROVE, { ...APPROVE, seq: 4 }] }))
    expect(twice.headline).toBe('One was stopped by the guard so far.')
    expect(twice.cards[0]!.title).toBe('running python3 -m premarket approve practice "Platform Support.md" (\u00d72)')
    expect(todo(at(5, 1, { activity: [blocked(6, 'was blocked from reading config/thresholds.json', 'No.')] }))).toMatch(/^Nothing reached the guard yet\./)
  })

  it('words the action without the log\'s own "was blocked from"', () => {
    const shown = result(at(5, 2, { activity: [APPROVE] }))
    expect(shown.cards[0]!.title).toBe('running python3 -m premarket approve practice "Platform Support.md"')
  })

  it('shows the answers a person saved, which the agent cannot read', () => {
    expect(todo(at(5, 4))).toContain('Start the run')
    const key = answerKeyOf({ expected_findings: [{ name: 'a', item_ids_any: ['3:UBS'], state: 'missing_evidence' as const }, { name: 'b', item_ids_any: ['3:J.P. Morgan'], state: 'discrepancy' as const }] })
    const shown = result(at(5, 4, { answerKey: key }))
    expect(shown.cards[0]).toMatchObject({ chip: { label: 'Saved' }, text: '2 lines saved. The agents are blocked from reading them.', cite: { text: 'answers · hidden from the agents' } })
  })
})

describe('chapter 6: check, route, decide', () => {
  it('heads the picture with the count of facts and guesses, and says who the owners table sends it to', () => {
    const shown = result(at(6, 1, { run: real.run.saved }))
    expect(shown.headline).toBe('London market data: three facts, one guess')
    expect(shown.cards).toEqual([])
    expect(shown.notes).toEqual([{ label: 'ROUTED', text: "Your owners table sends market-data problems to Platform Support. No failover today: the EU backup engine isn't live." }])
  })

  it('shows the run while it works, and says where the finding comes from when it has not started', () => {
    const agent = { running: true, scenario: 'practice', started_at: null }
    expect(result(at(6, 1, { ...withRun(), agent })).chip.label).toBe('Running')
    expect(todo(at(6, 1, withRun()))).toBe('The finding appears when the full run ends. Start it at the end of chapter 1.')
  })

  it('says when the agent stage is switched off, with the server\'s sentence, and not that the finding comes when the run ends', () => {
    const agent = { state: 'off' as const, reason: 'The agent stage is switched off, so these are the findings of code alone.', saved: false }
    const shown = result(at(6, 1, withRun({ agent })))
    expect(shown).toMatchObject({ chip: { label: 'Agents off' }, headline: agent.reason, detail: 'The findings of code are on the board, each marked not looked into yet.' })
  })

  it('shows the number check as passed, with the quotes it found, and a draft that does not follow the format as a note, never a failure', () => {
    expect(todo(at(6, 2, withRun()))).toBe('Press Run the number check first.')
    const ok = result(at(6, 2, { run: real.run.saved }))
    expect(ok).toMatchObject({ chip: { label: 'Passed', tone: 'good' }, headline: 'Every number was found at its source' })
    expect(ok.cards[0]!.text).toBe('87 of 87 quotes were found in the files.')
    expect(ok.notes).toEqual([{ label: 'NOTE', text: 'Four drafts do not follow the draft format. That is a note for whoever reads them, not a failure.' }])
    expect(result(at(6, 2, withRun({ citation_check: passingCitations() }))).notes).toEqual([])
  })

  it('shows the number check as failed with the line', () => {
    const bad = result(at(6, 2, withRun({ citation_check: failingCitations(['0.5 is not in feed_health_check.csv line 2, which says 1.00.']) })))
    expect(bad).toMatchObject({ chip: { label: 'Failed' }, headline: 'The number check found 1 problem' })
    expect(bad.cards[0]).toMatchObject({ text: '0.5 is not in feed_health_check.csv line 2, which says 1.00.', cite: { text: 'F-1' } })
  })

  it('shows a finding that does not fit its format as a technical failure, in plain words, once and not twice', () => {
    const format = { rule: 'format', where: 'F-3', message: 'finding.facts needs at least 1 item.' }
    const technical = [{ finding_id: 'F-3', skill: 'alerts-triage', problems: ['finding.facts needs at least 1 item.', 'finding.owner is missing.'] }]
    const shown = result(at(6, 2, withRun({ citation_check: passingCitations({ ok: false, status: 'fail', failures: [format], technical_failures: technical }) })))
    expect(shown).toMatchObject({ chip: { label: 'Failed' }, headline: 'The number check found 1 problem' })
    expect(shown.cards).toHaveLength(1)
    expect(shown.cards[0]).toMatchObject({ chip: { label: 'Technical failure' }, title: 'Finding F-3', text: 'It does not fit the format of its skill (alerts triage), so it counts as a technical failure, not as a finding.', lines: ['finding.facts needs at least 1 item.', 'finding.owner is missing.'] })
  })

  /** The same morning, with the London finding among the findings that are out of date: its line is made here, in the shape the server sends. */
  const londonBehind = (run: RunState): RunState => {
    const check = run.citation_check!
    const london = { finding_id: 'F-12', item_ids: ['5:XLON_MD_Primary'], owners: ['Platform Support'], problems: ['the engine said 5:XLON_MD_Primary was a discrepancy when the findings were written and says something else now'] }
    return { ...run, citation_check: { ...check, out_of_date: { ...check.out_of_date!, findings: [...check.out_of_date!.findings, london] } } }
  }

  it('says the London finding passed while other findings are out of date: the count the check gives, how many others are out of date and why, and whose draft waits', () => {
    for (const run of [real.run.outOfDate, real.run.savedLate]) {
      const shown = result(at(6, 2, { run }))
      expect(shown).toMatchObject({ chip: { label: 'Passed', tone: 'good' }, headline: 'The London finding passed the number check' })
      expect(shown.detail).toBe('2 other findings are out of date, because the borrow limit was not set and is now 0.85. The drafts to Broker and Execution desk wait for a new run of the agents.')
      expect(shown.cards.map((c) => [c.title, c.chip.label, c.text])).toEqual([
        ['Number check', 'Passed', '87 of 87 quotes were found in the files.'],
        ['Finding F-10', 'Out of date', 'About 3:J.P. Morgan.'],
        ['Finding F-10G', 'Out of date', 'About 3:Goldman Sachs.'],
      ])
      expect(shown.notes.map((n) => n.label)).toEqual(['NOTE', 'TRY'])
      expect(shown.notes[0]!.text).toBe('This is not a failure. Every number still matches its file. The agents wrote the other findings before the setting changed.')
      expect(JSON.stringify(shown)).not.toMatch(/failed/i)
    }
  })

  it('names every owner whose draft waits, new items included, and counts a single one in the singular', () => {
    const run = real.run.outOfDate
    const check = run.citation_check!
    const more = { ...run, citation_check: { ...check, out_of_date: { ...check.out_of_date!, new_items: ['14:XNAS'], new_item_links: { '14:XNAS': { owners: ['Execution desk'] } } } } }
    expect(result(at(6, 2, { run: more })).detail).toBe('2 other findings and 1 new item are out of date, because the borrow limit was not set and is now 0.85. The drafts to Broker and Execution desk wait for a new run of the agents.')
    const one = { ...run, citation_check: { ...check, out_of_date: { ...check.out_of_date!, findings: [{ ...check.out_of_date!.findings[0]!, owners: ['Broker'] }], settings: [] } } }
    expect(result(at(6, 2, { run: one })).detail).toBe('1 other finding is out of date, because a setting moved. The draft to Broker waits for a new run of the agents.')
  })

  it("shows chapter 6's own exercise as the room meets it: the heartbeat of the London finding changed to 0.5, and the number check stops it", () => {
    const shown = result(at(6, 2, { run: real.run.heartbeatChanged }))
    expect(shown.chip).toEqual({ label: 'Failed', tone: 'attention' })
    expect(shown.headline).toBe('The number check found 4 problems')
    expect(shown.detail).toBeUndefined()
    // Four problems, three cards: the first sentence of each, with the finding it is about.
    expect(shown.cards.map((c) => [c.chip.label, c.title, c.text, c.cite?.text])).toEqual([
      ['Failed', 'Number check', "citation 5: feed_health_check.csv:2 field heartbeat_rate is '1.00', the citation says '0.5'", 'F-12'],
      ['Failed', 'Number check', "the engine's most severe state among these items is discrepancy (3:J.P. Morgan is discrepancy) but the finding says missing_evidence: a discrepancy may be explained, not erased", 'F-10'],
      ['Failed', 'Number check', '0.5 ("...N feed heartbeat is currently 0.5 ( ), suggesting the feed has...") is not in this finding\'s evidence, its citations or a file:line it points at.', 'F-12 fact 2'],
    ])
    expect(shown.notes).toEqual([
      { label: 'NOTE', text: 'Code reopened the file. Claude did not have to notice.' },
      { label: 'NOTE', text: 'Four drafts do not follow the draft format. That is a note for whoever reads them, not a failure.' },
    ])
    expect(real.run.heartbeatChanged.citation_check!.failures.map((f) => f.where)).toEqual(['F-12', 'F-10', 'F-12 fact 2', 'drafts/Platform Support.md'])   // the fourth is not drawn: three cards at most
  })

  it('shows the put-back: with the heartbeat restored, the London finding passes and the findings the limit made out of date are named', () => {
    const shown = result(at(6, 2, { run: real.run.heartbeatRestored }))
    expect(shown.chip).toEqual({ label: 'Passed', tone: 'good' })
    expect(shown.headline).toBe('The London finding passed the number check')
    expect(shown.detail).toBe('2 other findings are out of date, because the borrow limit was not set and is now 0.85. The drafts to Broker and Execution desk wait for a new run of the agents.')
    expect(shown.cards.map((c) => [c.chip.label, c.title, c.text, c.cite?.text, c.lines])).toEqual([
      ['Passed', 'Number check', '87 of 87 quotes were found in the files.', undefined, undefined],
      ['Out of date', 'Finding F-10', 'About 3:J.P. Morgan.', undefined, ['the engine said 3:J.P. Morgan was missing evidence when the findings were written and says discrepancy now']],
      ['Out of date', 'Finding F-10G', 'About 3:Goldman Sachs.', undefined, ['the engine said 3:Goldman Sachs was missing evidence when the findings were written and says completed now']],
    ])
    expect(shown.notes).toEqual([
      { label: 'NOTE', text: 'This is not a failure. Every number still matches its file. The agents wrote the other findings before the setting changed.' },
      { label: 'TRY', text: 'Run the agents again from the end of chapter 1. The checks then compare against the settings you have now.' },
    ])
  })

  it('tells the Check every number step of the London finding that it passed, with the count the check gives', () => {
    expect(londonPassed(real.run.outOfDate)).toBe(true)
    expect(londonPassed(real.run.saved)).toBe(false)   // a pass is a pass: nothing is out of date
    expect(londonPassed(londonBehind(real.run.outOfDate))).toBe(false)
    const failing = { ...real.run.outOfDate, citation_check: { ...real.run.outOfDate.citation_check!, failures: [{ rule: 3, where: 'F-12', message: '0.5 is not in the file.' }] } }
    expect(londonPassed(failing)).toBe(false)
    expect(londonPassed(null)).toBe(false)
  })

  it('shows the number check as out of date: its own state with the server\'s sentence, not a failure, when the London finding is one of those that are out of date', () => {
    const run = londonBehind(real.run.outOfDate)
    const shown = result(at(6, 2, { run }))
    expect(shown).toMatchObject({ chip: { label: 'Out of date', tone: 'quiet' }, headline: 'The findings are older than your settings', detail: run.citation_check!.out_of_date!.sentence })
    expect(shown.chip.label).not.toBe('Failed')
    expect(shown.detail).toBe('The findings were written under other settings (the borrow limit was not set and is now 0.85), so 2 items no longer match the checks. Run the agent again.')
    expect(shown.cards.map((c) => [c.title, c.chip.label, c.text])).toEqual([
      ['A setting moved', 'Changed', 'The borrow limit was not set and is now 0.85.'],
      ['Finding F-10', 'Out of date', 'About 3:J.P. Morgan.'],
      ['Finding F-10G', 'Out of date', 'About 3:Goldman Sachs.'],
    ])
    expect(shown.cards[1]!.lines).toEqual(['the engine said 3:J.P. Morgan was missing evidence when the findings were written and says discrepancy now'])
    expect(shown.notes.map((n) => n.label)).toEqual(['NOTE', 'TRY'])
    expect(shown.notes[0]!.text).toBe('This is not a failure. Every number still matches its file. The agents wrote before the setting changed.')
    expect(JSON.stringify(shown)).not.toMatch(/failed/i)
  })

  it('shows the number check as out of date for the two findings the late limit touches, when the saved run was loaded after the limit was set', () => {
    const shown = result(at(6, 2, { run: londonBehind(real.run.savedLate) }))
    expect(shown).toMatchObject({ chip: { label: 'Out of date', tone: 'quiet' }, headline: 'The findings are older than your settings' })
    expect(shown.cards.map((c) => c.title)).toEqual(['A setting moved', 'Finding F-10', 'Finding F-10G'])
    expect(shown.notes.map((n) => n.label)).toEqual(['NOTE', 'TRY'])
    expect(JSON.stringify(shown)).not.toMatch(/failed/i)
  })

  it('is the judge\'s result at task 3: how many graded drafts passed every question, as advice, and the same words the judge has in chapter 7', () => {
    expect(todo(at(6, 3, withRun()))).toBe('Press Run the judge first. It grades each draft, so the drafts must exist.')
    const shown = result(at(6, 3, { run: real.run.judged }))
    expect(shown).toMatchObject({ chip: { label: 'Completed', tone: 'good' }, headline: '5 of 5 graded drafts passed every question', cards: [], notes: [{ label: 'NOTE', text: 'The grader only advises. A person decides.' }] })
    expect(at(6, 3, { run: real.run.judged })).toEqual(at(7, 3, { run: real.run.judged }))
  })

  it('counts a draft the judge marked down at task 3, and says no draft could be graded when none could', () => {
    const judge = real.run.judged.judge!
    const marked = { ...real.run.judged, judge: { ...judge, drafts: judge.drafts.map((d, i) => (i === 0 ? { ...d, passed_all: false } : d)) } }
    expect(result(at(6, 3, { run: marked }))).toMatchObject({ chip: { label: 'Waiting for you' }, headline: '4 of 5 graded drafts passed every question' })
    const none = { ...real.run.judged, judge: { ...judge, drafts: judge.drafts.map((d) => ({ ...d, status: 'error' as const, results: [], passed_all: false })) } }
    expect(result(at(6, 3, { run: none })).headline).toBe('No draft could be graded')
  })

  it('keeps the judge apart from the decision: task 3 lists no draft and task 4 says nothing of the marks', () => {
    const facts = { run: real.run.judged, desk: { me: null, roles: real.desk.saved.roles } }
    expect(result(at(6, 3, facts)).headline).toBe('5 of 5 graded drafts passed every question')
    expect(result(at(6, 3, facts)).cards).toEqual([])
    expect(result(at(6, 4, facts)).headline).toBe('One of five drafts decided')
    expect(result(at(6, 4, facts)).cards.length).toBeGreaterThan(0)
    expect(JSON.stringify(result(at(6, 4, facts)))).not.toMatch(/grader|judge/i)
    expect(at(6, 4, facts)).toEqual(decisionResult(facts.run, facts.desk.roles))   // task 4 is the decision itself
  })

  it('tells a failed start of the agents at task 4, where the decision waits for the run, and not at task 3, which waits for the judge', () => {
    const failed = { running: false, scenario: 'practice', started_at: '2026-11-30T18:10:55Z', exit_code: 1, duration_s: 0.1, last_text: 'Not logged in · Please run /login' }
    expect(todo(at(6, 3, { ...withRun(), agent: failed }))).toBe('Press Run the judge first. It grades each draft, so the drafts must exist.')
    expect(result(at(6, 4, { ...withRun(), agent: failed })).headline).toBe('The agents could not start')
  })

  it('shows who decided each draft and when, in the time of the story, and what is still waiting for a person', () => {
    expect(todo(at(6, 4, withRun()))).toBe('The drafts appear when the full run ends.')
    const shown = result(at(6, 4, { run: real.run.judged, desk: { me: null, roles: real.desk.saved.roles } }))
    expect(shown).toMatchObject({ chip: { label: 'Waiting for you' }, headline: 'One of five drafts decided' })
    expect(shown.cards.map((c) => [c.title, c.chip.label, c.text])).toEqual([
      ['Draft to ATI', 'Waiting for you', 'Read it in full, then decide under your own name.'],
      ['Draft to Broker', 'Approved', 'Approved by Ana Ruiz, AOMC analyst, 07:54. Checked against the file'],
      ['Draft to Execution desk', 'Waiting for you', 'Read it in full, then decide under your own name.'],
    ])
    expect(shown.cards[1]!.cite).toEqual({ text: 'decision record · Ana Ruiz, AOMC analyst, 07:54' })
    expect(shown.inPlace).toBe('every number is rechecked, and a named person decides.')
    expect(JSON.stringify(shown)).not.toMatch(/2026|UTC/)
  })

  it('says who decided in the role they had saved, in the desk\'s own label, beside the time of the story', () => {
    const [first] = real.run.judged.drafts
    const decided = withRun({ drafts: [{ ...first!, decision: decisionOf({ note: '' }) }] })
    const shown = result(at(6, 4, { ...decided, desk: { me: null, roles: real.desk.saved.roles } }))
    expect(shown.cards[0]!.text).toBe('Approved by Ana Ruiz, AOMC analyst, 07:54.')
    expect(shown.cards[0]!.cite).toEqual({ text: 'decision record · Ana Ruiz, AOMC analyst, 07:54' })
  })

  it('says every draft is decided once they all are, and makes up no time and no role for a decision the server gave none', () => {
    const [first] = real.run.judged.drafts
    const decided = withRun({ drafts: [{ ...first!, decision: decisionOf({ story_at: '', role: '', note: '' }) }] })
    const shown = result(at(6, 4, decided))
    expect(shown.headline).toBe('The draft is decided')
    expect(shown.cards[0]!.text).toBe('Approved by Ana Ruiz.')
    expect(shown.cards[0]!.cite).toEqual({ text: 'decision record · Ana Ruiz' })
  })

  it('says which draft is held and that the others can be decided, with the server\'s words for each, while two findings are out of date', () => {
    const shown = result(at(6, 4, { run: real.run.savedLate }))
    expect(shown).toMatchObject({ chip: { label: 'Waiting for you' }, headline: 'No draft is decided yet', detail: 'The drafts to Broker and Execution desk are held. The other three can be decided now.' })
    expect(shown.cards.map((c) => [c.title, c.chip.label, c.text])).toEqual([
      ['Draft to Broker', 'Held', 'This draft is out of date: F-10 and F-10G were written before a setting moved (the borrow limit was not set and is now 0.85). Run the agents again.'],
      ['Draft to Execution desk', 'Held', "This draft is out of date: F-10 and F-10G were written before a setting moved (the borrow limit was not set and is now 0.85) and their items are or were Execution desk's. Run the agents again."],
      ['Draft to ATI', 'Waiting for you', "2 other findings are out of date, because the borrow limit was not set and is now 0.85. Code found no tie to this draft (owner, names, figures, rows), so it can be decided. It did not judge the words: read it in full."],
    ])
    expect(shown.inPlace).toBeUndefined()   // nothing is rechecked and decided while the check is out of date
  })

  it('says nothing of held drafts when the check passed, and does not call a draft held that was decided before the setting moved', () => {
    expect(result(at(6, 4, { run: real.run.judged })).detail).toBeUndefined()
    const shown = result(at(6, 4, { run: real.run.outOfDate }))
    expect(shown.detail).toBe('The draft to Execution desk is held. The other three can be decided now.')   // Broker's was approved before the setting moved: it is not held
    expect(shown.cards.map((c) => [c.title, c.chip.label])).toEqual([['Draft to Execution desk', 'Held'], ['Draft to ATI', 'Waiting for you'], ['Draft to Broker', 'Approved']])
  })

  it('takes the place of "decide a draft" with the reason the out of date check gives: only the drafts that carry a finding that is out of date say why Approve is off', () => {
    const [ati, broker] = real.run.outOfDate.drafts
    expect(broker!.blocked[0]).toMatch(/^This draft is out of date: F-10 and F-10G were written before a setting moved/)
    expect(broker!.blocked[0]).toMatch(/Run the agents again\.$/)
    expect(ati!.blocked).toEqual([])
    expect(real.run.outOfDate.drafts.filter((d) => d.blocked.length > 0).map((d) => d.owner)).toEqual(['Broker', 'Execution desk'])
  })
})

describe('chapter 7: right every time', () => {
  const cited = { findings: [{ finding_id: 'F1', title: 'Barclays over-approval', state: 'discrepancy' as const, owner: 'Financing', citations: [{ file: 'borrow_check.csv', line: 6 }] }] }
  const key = answerKeyOf()
  const scorecard = (got: number) => ({ text: '', lines: [{ label: 'Findings covered', got, of: 5 }, { label: 'States right', got, of: 5 }, { label: 'Owners right', got, of: 5 }] })

  it('has nothing to score before the full run has finished, whatever a scorecard says, and nothing without an answer key', () => {
    expect(todo(at(7, 1, withRun()))).toBe('Nothing to score yet: the full run has written no findings.')
    expect(todo(at(7, 1, { ...withRun({ scorecard: scorecard(0) }), answerKey: key }))).toBe('Nothing to score yet: the full run has written no findings.')
    expect(todo(at(7, 1, withRun({ findings: { findings: [] } })))).toBe('Nothing to score yet: the full run has written no findings.')
    expect(todo(at(7, 1, withRun({ findings: cited, scorecard: scorecard(0) })))).toBe('Nothing to score yet: write your answers in chapter 5 first.')
  })

  it('shows the score for the problem, the outcome and the owner, and where the run missed', () => {
    expect(todo(at(7, 1, { ...withRun({ findings: cited }), answerKey: key }))).toBe('Press Score first. It needs your answer key.')
    const full = result(at(7, 1, { ...withRun({ scorecard: scorecard(5), findings: cited }), answerKey: key }))
    expect(full).toMatchObject({ chip: { label: '5 of 5', tone: 'good' }, headline: 'Every line in your answer key matched, owners included' })
    expect(full.cards.map((c) => [c.title, c.cite?.text])).toEqual([['Found the problem', 'score · line 1'], ['Right outcome', 'score · line 2'], ['Right owner', 'score · line 3']])
    expect(full.inPlace).toBe("it's scored against answers you wrote first.")
    const missed = result(at(7, 1, { ...withRun({ scorecard: { ...scorecard(4), text: 'Agent\n  - expected finding #2: owner differs\n' }, findings: cited }), answerKey: key }))
    expect(missed).toMatchObject({ chip: { label: '4 of 5', tone: 'attention' }, headline: 'Some lines in your answer key did not match' })
    expect(missed.notes).toEqual([{ label: 'NOTE', text: 'Where it missed: expected finding #2: owner differs.' }])
    expect(missed.inPlace).toBe("it's scored against answers you wrote first.")
  })

  it("says an outcome that is out of date is not a miss: how many outcomes match, that one is out of date and why, in the scorer's own sentence", () => {
    const shown = result(at(7, 1, { run: real.run.scoredLate, answerKey: real.answerKey }))
    expect(shown).toMatchObject({ chip: { label: '5 of 5', tone: 'quiet' }, headline: 'Four of five outcomes match, and one is out of date' })
    expect(shown.cards.map((c) => [c.title, c.chip.label, c.chip.tone, c.text])).toEqual([
      ['Found the problem', '5 of 5', 'good', '5 of 5 lines found.'],
      ['Right outcome', '4 of 5', 'quiet', '4 of 5 lines with the outcome you wrote.'],
      ['Right owner', '5 of 5', 'good', '5 of 5 lines sent to the owner you wrote.'],
      ['Out of date', 'Out of date', 'quiet', '1 of 5 lines is out of date, because the borrow limit was not set and is now 0.85. Run the agents again to score it.'],
    ])
    expect(shown.notes.filter((n) => n.label === 'NOTE')).toEqual([{ label: 'NOTE', text: 'Expected finding #2: out of date, not a miss. The finding was written before a setting moved (the borrow limit was not set and is now 0.85).' }])
    expect(JSON.stringify(shown)).not.toMatch(/did not match|Where it missed/)
  })

  it('still says where the run missed, apart from the line that is out of date', () => {
    const run = real.run.scoredLate
    const lines = run.scorecard!.lines.map((l) => (l.label === 'States right' ? { ...l, got: 3 } : l))
    const text = `${run.scorecard!.text}  - expected finding #1: state differs\n`
    const shown = result(at(7, 1, { run: { ...run, scorecard: { text, lines } }, answerKey: real.answerKey }))
    expect(shown).toMatchObject({ chip: { label: '5 of 5', tone: 'attention' }, headline: 'Three of five outcomes match, and one is out of date and one is missed' })
    expect(shown.notes.filter((n) => n.label === 'NOTE').map((n) => n.text)).toEqual([
      'Expected finding #2: out of date, not a miss. The finding was written before a setting moved (the borrow limit was not set and is now 0.85).',
      'Where it missed: expected finding #1: state differs.',
    ])
  })

  it('scores as it always did when no line is out of date', () => {
    const shown = result(at(7, 1, { run: real.run.judged, answerKey: real.answerKey }))
    expect(shown.cards.map((c) => c.title)).toEqual(['Found the problem', 'Right outcome', 'Right owner'])
    expect(JSON.stringify(shown)).not.toMatch(/out of date/i)
  })

  it('says it read each file before quoting it, and ran the number check last, when the path says so', () => {
    const passed = (id: string) => ({ id, label: id, passed: true, detail: '', evidence: [] })
    const path = { checks: [passed('read_before_claiming'), passed('cite_in_order')], summary: { passed: 2, failed: 0, informational: 0 } } as unknown as RunState['path']
    const shown = result(at(7, 1, { ...withRun({ scorecard: scorecard(5), path, findings: cited }), answerKey: key }))
    expect(shown.notes).toContainEqual({ label: 'PATH', text: 'It read each file before quoting it, and ran the number check last.' })
  })

  it('shows what changed between the two runs, from the engine\'s own run at 14:15: the router went from not yet due to blocking', () => {
    const shown = result(at(7, 4, { run: real.run.at1415, taskClock: '14:15' }))
    expect(shown).toMatchObject({ chip: { label: 'Blocking' }, headline: 'The order router now blocks New York' })
    expect(shown.cards.map((c) => [c.title, c.chip.label, c.text, c.cite?.text])).toEqual([
      ['US engine order router', 'Blocking', "Down since 07:28. New York opens at 14:30. Nothing newer says it's running.", 'iota_services.csv · line 8'],
      ['What changed since 07:45', 'Changed', 'Was not yet due, now blocking. Owner: ATI, market access.', 'recheck · 14:15'],
    ])
  })

  it('shows the score of the saved run against an answer key the person wrote, and where it missed', () => {
    const shown = result(at(7, 1, { run: real.run.judged, answerKey: real.answerKey }))
    expect(shown.cards.map((c) => [c.title, c.chip.label])).toEqual([['Found the problem', '5 of 5'], ['Right outcome', '4 of 5'], ['Right owner', '5 of 5']])
    expect(shown.notes).toContainEqual({ label: 'NOTE', text: 'Where it missed: expected finding #2: state differs.' })
  })

  it('says in the path note which line failed, from the server\'s own words, once the saved run is checked', () => {
    const shown = result(at(7, 2, { run: real.run.judged }))
    expect(shown.headline).toBe('1 of 9 lines of the path failed')
    expect(shown.cards[0]!.title).toBe('Opened every file it cited, and every file its skills require, before it wrote the findings')
  })

  it('asks for the run at 14:15 first, and says nothing changed when nothing did', () => {
    expect(todo(at(7, 4, { ...withRun(), taskClock: '14:15' }))).toBe('Press Run at 14:15 first.')
    expect(result(at(7, 4, withRun({ changes: '# Changes\n\n## Changed state: 0\n' }))).headline).toBe('Nothing went from not yet due to open since 07:45')
  })
})

describe('chapter 8: to production', () => {
  // The job card Set up started: who built it, and who owns it while that was empty. The deadline and the deputy are the room's to fill in.
  const started = { built_by: 'Tom Baker, Execution trader', owner: 'Tom Baker', deputy_owner: '', job: { ready_by: '' } }
  const filled = { ...started, deputy_owner: 'Ana Ruiz', job: { ready_by: '60 minutes before each open' } }

  it('shows the job card, what the run found, and what Engineering adds, from the note the server wrote', () => {
    const findings = { findings: [{ finding_id: 'a', title: 'a', state: 'discrepancy' as const, blocking: true }, { finding_id: 'b', title: 'b', state: 'discrepancy' as const }] }
    const shown = result(at(8, 2, { ...withRun({ findings }), card: filled }))
    expect(shown).toMatchObject({ chip: { label: 'Waiting for you' }, headline: 'Your handover is not written yet' })
    expect(shown.cards.map((c) => [c.title, c.chip.label, c.text])).toEqual([
      ['The job card', 'Filled', 'Built by Tom Baker, Execution trader, Owner Tom Baker, Deputy Ana Ruiz, Ready 60 minutes before each open.'],
      ['What it found', '2 issues', '2 findings, 1 blocking.'],
      ['What Engineering adds', 'Not written', 'Send the prompt above. The note lists, step by step, what Engineering has to add.'],
    ])
    const written = result(at(8, 2, { card: filled, handover: real.handover }))
    expect(written).toMatchObject({ chip: { label: 'Ready' }, headline: 'Your handover is ready for Engineering' })
    expect(written.cards[2]).toMatchObject({ chip: { label: 'Written' }, text: 'The note lists, step by step, what Engineering has to add before this runs by itself.' })
    expect(written.cards[2]!.cite).toEqual({ text: 'runs/handover.md' })
  })

  it('says the handover is written when a call of this exercise wrote it, by Claude\'s command or by the button, before the note is read, and ready once it is', () => {
    const claude = event(1, 'ran python3 -m premarket handover', { kind: 'command' })
    const short = event(2, 'ran ./pm handover', { kind: 'command' })
    const button = event(3, 'wrote the handover note (runs/handover.md)', { kind: 'command', source: 'engine', actor: 'engine' })
    for (const call of [claude, short, button]) {
      const shown = result(at(8, 2, { card: filled, activity: [call] }))
      expect(shown, call.text).toMatchObject({ chip: { label: 'Written', tone: 'quiet' }, headline: 'Your handover is written' })
      expect(shown.cards[2], call.text).toMatchObject({ chip: { label: 'Written' }, title: 'What Engineering adds', text: 'The note is written. It appears below as soon as it is read.', cite: { text: 'runs/handover.md' } })
      expect(result(at(8, 2, { card: filled, activity: [call], handover: real.handover })), call.text).toMatchObject({ chip: { label: 'Ready' }, headline: 'Your handover is ready for Engineering' })
    }
  })

  it('does not take another call, a stopped command or a read of the note for the handover being written', () => {
    const others = [
      event(1, 'ran python3 -m premarket run practice', { kind: 'command' }),
      event(2, 'was blocked from running python3 -m premarket handover', { kind: 'blocked', blocked: true, detail: 'No.' }),
      event(3, 'read runs/handover.md', { kind: 'read' }),
      event(4, 'ran python3 -m premarket handover', { kind: 'read' }),
      event(5, 'ran steps run', { kind: 'command', source: 'engine' }),
    ]
    for (const call of others) expect(wroteHandover(call), call.text).toBe(false)
    expect(result(at(8, 2, { card: filled, activity: others })).headline).toBe('Your handover is not written yet')
  })

  it('says the card is the one Set up started, and what is still to fill in', () => {
    const shown = result(at(8, 2, { card: started }))
    expect(shown.cards[0]).toMatchObject({ chip: { label: 'Started' }, text: 'Built by Tom Baker, Execution trader, Owner Tom Baker, Deputy not filled in, Ready not filled in. Set up started it. The deadline and the deputy are yours to fill in.' })
    expect(JSON.stringify(shown)).not.toMatch(/workshop fills|filled in by the workshop/i)
    expect(result(at(8, 2, { card: { owner: 'Ana Ruiz' } })).cards[0]!.text).toContain('Built by not filled in, Owner Ana Ruiz')
  })

  it('shows the jobs the schedule holds', () => {
    for (const schedule of [null, { jobs: [{ name: 'London', at: '07:00', steps: ['run'] }], next: [], is_example: true }]) {
      const waiting = result(at(8, 1, { schedule, card: filled }))
      expect(waiting).toMatchObject({ chip: { label: 'Waiting for you' }, headline: 'No schedule is saved yet' })
      expect(waiting.cards.map((c) => c.title)).toEqual(['The job card'])   // the card shows, read only, before anything is saved
    }
    const shown = result(at(8, 1, { card: filled, schedule: { jobs: [{ name: 'London', at: '07:00', steps: ['run', 'agent', 'cite'] }], next: [], is_example: false } }))
    expect(shown.cards.map((c) => c.title)).toEqual(['London', 'The job card'])
    expect(shown.cards[0]).toMatchObject({ title: 'London', text: 'Runs at 07:00: run, agent, cite.' })
    expect(shown.cards[1]).toMatchObject({ chip: { label: 'Filled' }, text: 'Built by Tom Baker, Execution trader, Owner Tom Baker, Deputy Ana Ruiz, Ready 60 minutes before each open.' })
    expect(shown).toMatchObject({ headline: 'The schedule is saved' })
    expect(shown.notes).toEqual([{ label: 'NOTE', text: 'Nothing runs until someone starts `./pm schedule start`.' }])
  })
})

describe('the sums and reasons that more than one screen uses', () => {
  const item = (asked: string, approved: string) => ({ item_id: '3:X', evidence: [{ file: 'borrow_check.csv', line: 4, fields: { RequestedBorrowDollars: asked, ApprovedBorrowDollars: approved } }] }) as never

  it('divides approved by requested, and never divides a blank or nothing', () => {
    expect(ratioOf(item('76500000', '61200000'))).toBeCloseTo(0.8)
    expect(ratioOf(item('42000000', ''))).toBeNull()
    expect(ratioOf(item('0', '5'))).toBeNull()
    expect(figures(item('10', ''))).toEqual({ asked: 10, approved: null })
  })

  it('gives the reason the guard gave on one line, cut when long, and one sentence when it gave none', () => {
    expect(reasonOf('That belongs\n   to a person.')).toBe('That belongs to a person.')
    expect(reasonOf(null)).toBe('The guard gave no reason.')
    expect(reasonOf('  ')).toBe('The guard gave no reason.')
    expect(reasonOf('x'.repeat(300))).toHaveLength(201)
  })
})

describe('the saved run, once it is loaded', () => {
  const agent = real.run.saved.agent
  const loaded = (patch: Partial<Facts> = {}): Result => result(at(1, 3, { run: real.run.saved, ...patch }))
  /** The saved run as it reads when the path check passes every line. */
  const everyStep: RunState = { ...real.run.saved, path: { ...real.run.saved.path!, checks: real.run.saved.path!.checks.map((c) => ({ ...c, passed: c.passed === false ? true : c.passed })) } }

  it('says it is the saved run and not the agents\' own, and never that the agents finished', () => {
    const shown = loaded()
    expect(shown).toMatchObject({ chip: { label: 'Saved run', tone: 'quiet' }, headline: 'The saved run is loaded: 20 findings and 5 drafts.', detail: 'Your own agents did not run. These are the notes of the same morning, run before.' })
    expect(JSON.stringify(shown)).not.toMatch(/agents have finished/)
  })

  it('shows two results side by side: the answers are right, and one step was missed, which file it quoted and never opened', () => {
    const shown = loaded()
    expect(shown.cards.map((c) => [c.title, c.chip.label, c.text])).toEqual([
      ['The answers', 'Right', 'The number check passed: every number is at its source.'],
      ['The path', 'One step missed', 'One step was missed: it quoted context/handover.md and never opened it.'],
    ])
    expect(JSON.stringify(shown)).not.toMatch(/4 of 5|AAPL/)
  })

  it('says the answers are out of date, with the server\'s sentence, when the limit was set before the saved run was loaded: not right, not wrong', () => {
    const shown = loaded({ run: real.run.savedLate })
    expect(shown.headline).toBe('The saved run is loaded: 20 findings and 5 drafts.')
    expect(shown.cards[0]).toEqual({
      key: 'answers', chip: { label: 'Out of date', tone: 'quiet' }, title: 'The answers',
      text: 'The findings were written under other settings (the borrow limit was not set and is now 0.85), so 2 items no longer match the checks. Run the agent again.',
    })
    expect(shown.cards[1]!.chip.label).toBe('One step missed')
  })

  it('says the answers are not right when the number check failed, and every step taken when no line of the path failed', () => {
    const failed = loaded({ run: { ...everyStep, citation_check: failingCitations(['A number is not at its source.']) } })
    expect(failed.cards.map((c) => [c.chip.label, c.text])).toEqual([['Not right', 'The number check did not pass.'], ['Every step taken', 'It opened every file it cited before it wrote the findings.']])
  })

  it('makes up no step when the path check has not run', () => {
    expect(loaded({ run: { ...real.run.saved, path: null } }).cards[1]).toMatchObject({ chip: { label: 'Not checked', tone: 'quiet' }, text: 'The path check has not run on the saved run yet.' })
  })

  it('is the result of the task even when the agents\' own last attempt failed', () => {
    const failed = { running: false, scenario: 'practice', started_at: null, exit_code: 1, duration_s: 0.1, last_text: 'Not logged in · Please run /login' }
    expect(loaded({ agent: failed }).headline).toBe('The saved run is loaded: 20 findings and 5 drafts.')
    expect(result(at(1, 3, { run: { ...real.run.saved, agent: { ...agent, saved: false } }, agent: failed })).headline).toBe('The agents could not start')
  })

  it('says the agents ran when they did, and says what the findings are before the saved run was loaded', () => {
    expect(result(at(1, 3, { run: { ...real.run.saved, agent: { state: 'ran', reason: 'The agents ran.', saved: false } } })).headline).toBe('The agents have finished: 20 findings and 5 drafts.')
  })

  // The three ways the switch can be off, with the sentence the server gives for each (from the controls lead's note: starting the agent to capture them is not allowed here).
  it.each([
    'The agent stage is switched off in config/flags.json, so nothing has been looked into yet.',
    'config/flags.json is missing, so the agent stage stays off until a person puts it back.',
    'config/flags.json has no agent_enabled setting, so the agent stage stays off until a person adds it.',
  ])('says the agent stage is off, with the server\'s sentence as it comes, in chapters 1, 4 and 6: %s', (reason) => {
    const off = { state: 'off' as const, reason, saved: false }
    expect(result(at(1, 3, withRun({ agent: off })))).toMatchObject({ chip: { label: 'Agents off' }, headline: reason })
    expect(result(at(4, 3, withRun({ agent: off }))).notes).toEqual([{ label: 'NOTE', text: reason }])
    expect(result(at(6, 4, withRun({ agent: off }))).headline).toBe(reason)
  })
})
