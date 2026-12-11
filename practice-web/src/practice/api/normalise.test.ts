import { describe, expect, it } from 'vitest'
import { real } from '../test/real'
import { normaliseActivity, normaliseAnswerKey, normaliseBoard, normaliseControls, normaliseDesk, normaliseJudgeOutcome, normaliseMeta, normalisePathOutcome, normaliseReady, normaliseRun, normaliseSource, normaliseTerminal } from '../../shared/api/normalise'
import type { RunState } from '../../shared/api/types'

/** A time the server recorded, as it writes it: the day, the time and Z. Which day it was changes each time the fixtures are captured again. */
const RECORDED_AT = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/

describe('normaliseRun', () => {
  it('makes a bare answer whole without inventing anything', () => {
    const out = normaliseRun({ scenario: 'practice', version: 'a1' }) as RunState
    expect(out).toMatchObject({ scenario: 'practice', version: 'a1', run: null, steps: [], markets: [], checks: [], threads: [], drafts: [], explained: [], findings: null, citation_check: null, changes: null, scorecard: null, judge: null, path: null, history: [], totals: null, canvas: null, agent: { state: 'unavailable', reason: '', saved: false } })
  })

  it('passes "nothing changed" through', () => {
    expect(normaliseRun({ unchanged: true })).toEqual({ unchanged: true })
  })

  it('fills in the lists inside checks, findings and drafts', () => {
    const out = normaliseRun({
      scenario: 's', version: 'v',
      checks: [{ check_id: '3', name: 'Borrow', state: 'discrepancy', items: [{ item_id: '3:A', state: 'discrepancy' }] }, { check_id: '4', state: 'completed' }],
      findings: { findings: [{ finding_id: 'F1', title: 't', state: 'discrepancy' }] },
      drafts: [{ name: 'Broker.md', decision: { decision: 'approved', by: 'Ana' } }],
    }) as RunState
    expect(out.checks[0]!.items[0]!.evidence).toEqual([])
    expect(out.checks[1]!.items).toEqual([])
    expect(out.findings!.findings[0]).toMatchObject({ citations: [] })
    expect(out.drafts[0]).toMatchObject({ text: '', owner: '' })
    expect(out.drafts[0]!.decision).toMatchObject({ by: 'Ana', note: '', standing: 'current' })
  })

  it('keeps a standing that says the text changed', () => {
    const out = normaliseRun({ scenario: 's', version: 'v', drafts: [{ name: 'a.md', decision: { decision: 'approved', by: 'Ana', standing: 'changed' } }] }) as RunState
    expect(out.drafts[0]!.decision!.standing).toBe('changed')
  })

  it('gives a draft from an older run an empty list of reasons, and keeps the reasons it has', () => {
    const out = normaliseRun({ scenario: 's', version: 'v', drafts: [{ name: 'old.md' }, { name: 'new.md', blocked: ['3:Barclays is not confirmed.'] }, { name: 'odd.md', blocked: 'nope' }] }) as RunState
    expect(out.drafts.map((d) => d.blocked)).toEqual([[], ['3:Barclays is not confirmed.'], []])
  })

  it('makes an explained item whole, and counts a decision as current only when the server says so', () => {
    const out = normaliseRun({
      scenario: 's', version: 'v',
      explained: [
        { item_id: '3:Barclays', engine_state: 'discrepancy', explanation: 'Raised by email.', digest: 'd1' },
        { item_id: '3:UBS', finding_id: 'F2', citations: [{ file: 'a.csv', line: '3-4', quote: 'q' }], confirmation: { decision: 'confirmed', by: 'Ana', at: '2026-11-23T07:41:00Z', current: true } },
        { item_id: '3:HSBC', confirmation: { decision: 'refused', by: 'Bo' } },
      ],
    }) as RunState
    expect(out.explained[0]).toMatchObject({ item_id: '3:Barclays', finding_id: null, citations: [], confirmation: null, digest: 'd1' })
    expect(out.explained[1]).toMatchObject({ finding_id: 'F2', explanation: '', digest: '', citations: [{ file: 'a.csv', line: '3-4', quote: 'q' }] })
    expect(out.explained[1]!.confirmation).toEqual({ decision: 'confirmed', by: 'Ana', role: '', at: '2026-11-23T07:41:00Z', story_at: '', note: '', current: true })
    expect(out.explained[2]!.confirmation).toMatchObject({ decision: 'refused', note: '', current: false })
  })

  it('reads explained that is not a list as an empty one', () => {
    expect((normaliseRun({ scenario: 's', version: 'v', explained: 'nope' }) as RunState).explained).toEqual([])
    expect((normaliseRun({ scenario: 's', version: 'v', explained: null }) as RunState).explained).toEqual([])
  })

  it('survives answers that are not objects at all', () => {
    expect(() => normaliseRun(null)).not.toThrow()
    expect(() => normaliseRun('nope')).not.toThrow()
    expect((normaliseRun([]) as RunState).checks).toEqual([])
  })
})

describe('normaliseRun and the AI judge', () => {
  const run = (patch: object) => normaliseRun({ scenario: 's', version: 'v', ...patch }) as RunState

  it('reads a run the judge has not graded as one with no judge', () => {
    const out = run({ drafts: [{ name: 'a.md' }] })
    expect(out.judge).toBeNull()
    expect(run({ judge: null })).toMatchObject({ judge: null })
    expect(run({ judge: 'nope' })).toMatchObject({ judge: null })
  })

  it('makes a bare judge whole without inventing a grade', () => {
    const out = run({ judge: { scenario: 's' } }).judge!
    expect(out).toMatchObject({ scenario: 's', model: '', runs: 0, criteria: [], drafts: [] })
    expect(out).not.toHaveProperty('effort')
    expect(out.calibration).toEqual({ status: 'uncalibrated', overall_agreement: null, labelled_drafts: 0, checked_at: null, reason: '' })
    expect(out.summary).toEqual({ drafts: 0, graded: 0, passed_all: 0, failed: 0, errors: 0, split: 0 })
    expect(out.usage).toEqual({ requests: 0, input_tokens: 0, output_tokens: 0 })
  })

  it('fills in the lists of a draft, and keeps what the server said', () => {
    const out = run({
      judge: {
        scenario: 's', runs: 3, calibration: { status: 'calibrated', overall_agreement: 0.9, labelled_drafts: 12, checked_at: '2026-11-22T10:00:00Z' },
        criteria: [{ id: 'ask', question: 'Is there a clear ask?' }],
        drafts: [
          { name: 'a.md', sha256: 'abc', status: 'graded', passed_all: true, results: [{ id: 'ask', verdict: 'pass', votes: { pass: 3, fail: 0 }, unanimous: true, reason: 'Yes.', quote: 'Please confirm' }] },
          { name: 'b.md', status: 'error', errors: [{ class: 'Timeout', message: 'Too slow.', run: 1 }] },
          { name: 'c.md' },
        ],
      },
    }).judge!
    expect(out.calibration).toMatchObject({ status: 'calibrated', overall_agreement: 0.9, labelled_drafts: 12 })
    expect(out.drafts[0]).toMatchObject({ sha256: 'abc', errors: [], passed_all: true, results: [{ id: 'ask', verdict: 'pass', quote: 'Please confirm' }] })
    expect(out.drafts[1]).toMatchObject({ status: 'error', results: [], passed_all: false, errors: [{ class: 'Timeout', message: 'Too slow.', run: 1 }] })
    expect(out.drafts[2]).toMatchObject({ sha256: '', status: 'graded', results: [], errors: [], passed_all: false })
  })

  it('reads a calibration status it does not know as uncalibrated, never as calibrated', () => {
    expect(run({ judge: { calibration: { status: 'trusted' } } }).judge!.calibration.status).toBe('uncalibrated')
    expect(run({ judge: { calibration: { status: 'below_threshold', overall_agreement: 0.6 } } }).judge!.calibration).toMatchObject({ status: 'below_threshold', overall_agreement: 0.6 })
    expect(run({ judge: { calibration: { overall_agreement: 'high' } } }).judge!.calibration.overall_agreement).toBeNull()
  })

  it('reads a verdict it does not know as a split, never as a pass, and counts the votes itself when it must', () => {
    const grades = run({ judge: { drafts: [{ name: 'a.md', results: [{ id: 'x', verdict: 'maybe' }, { id: 'y', verdict: 'pass', votes: { pass: 2, fail: 1 } }, { id: 'z', verdict: 'fail', votes: { pass: 0, fail: 3 } }] }] } }).judge!.drafts[0]!
    expect(grades.results.map((r) => r.verdict)).toEqual(['split', 'pass', 'fail'])
    expect(grades.results.map((r) => r.unanimous)).toEqual([true, false, true])
    expect(grades.results[0]).toMatchObject({ votes: { pass: 0, fail: 0 }, reason: '', quote: '' })
    expect(grades.passed_all).toBe(false)
  })

  it('leaves out entries that are not objects, and tolerates lists that are not lists', () => {
    const out = run({ judge: { criteria: 'nope', drafts: [null, 'x', { name: 'a.md', results: [null, 3], errors: 'bad' }] } }).judge!
    expect(out.criteria).toEqual([])
    expect(out.drafts).toHaveLength(1)
    expect(out.drafts[0]).toMatchObject({ name: 'a.md', results: [], errors: [] })
  })

  it('makes the answer of Run the judge whole', () => {
    expect(normaliseJudgeOutcome({ ok: true, passed: true, report: 'All pass.', result: { scenario: 's' } })).toMatchObject({ ok: true, passed: true, report: 'All pass.', result: { scenario: 's', drafts: [] } })
    expect(normaliseJudgeOutcome({ ok: true })).toEqual({ ok: true, passed: false, report: '', result: null })
    expect(normaliseJudgeOutcome(null)).toMatchObject({ passed: false, result: null })
  })
})

describe('normaliseRun and the path check', () => {
  const run = (patch: object) => normaliseRun({ scenario: 's', version: 'v', ...patch }) as RunState
  const line = { line: 9, ts: '2026-11-23T09:00:09Z', tool: 'Bash', summary: 'premarket approve', blocked: true, reason: 'belongs to a person', session: 's1', agent: null }

  it('reads an older run, which has no path and no history, as one the path was never checked on', () => {
    const out = run({ drafts: [{ name: 'a.md' }] })
    expect(out.path).toBeNull()
    expect(out.history).toEqual([])
    expect(run({ path: null })).toMatchObject({ path: null })
    expect(run({ path: 'nope', history: 'nope' })).toMatchObject({ path: null, history: [] })
    expect(run({ path: [] }).path).toBeNull()
  })

  it('makes a bare result whole without inventing a check', () => {
    const out = run({ path: { scenario: 's' } }).path!
    expect(out).toMatchObject({ scenario: 's', session: '', from: null, to: null, calls: 0, checks: [], blocked_calls: [], log_lines: [0, 0] })
    expect(out.summary).toEqual({ passed: 0, failed: 0, informational: 0 })
    expect(out.budget).toEqual({ tool_calls: 0, max_tool_calls: 0, minutes: 0, max_minutes: 0, max_repeats: 0, repeats: [] })
  })

  it('keeps pass, fail and information apart, and reads an unclear answer as information, never as a pass', () => {
    const out = run({ path: { scenario: 's', checks: [{ id: 'a', passed: true }, { id: 'b', passed: false }, { id: 'c', passed: null }, { id: 'd' }, { id: 'e', passed: 'yes' }] } }).path!
    expect(out.checks.map((c) => c.passed)).toEqual([true, false, null, null, null])
    // The counts come from the lines themselves, so they always match what is listed.
    expect(out.summary).toEqual({ passed: 1, failed: 1, informational: 3 })
  })

  it('fills in the evidence of a check and the blocked calls, and keeps what the log said', () => {
    const out = run({ path: { scenario: 's', log_lines: [3, 40], blocked_calls: [line, 'x'], checks: [{ id: 'own_lane', label: 'Lane', passed: false, detail: 'One call blocked.', evidence: [line, null, { line: 4 }] }, { id: 'budget' }] } }).path!
    expect(out.log_lines).toEqual([3, 40])
    expect(out.blocked_calls).toEqual([expect.objectContaining({ line: 9, tool: 'Bash', blocked: true, reason: 'belongs to a person', agent_type: '' })])
    expect(out.checks[0]!.evidence).toHaveLength(2)
    expect(out.checks[0]!.evidence[1]).toEqual(expect.objectContaining({ line: 4, ts: '', tool: '', summary: '', path: '', blocked: false, reason: '' }))
    expect(out.checks[1]).toMatchObject({ label: '', detail: '', evidence: [] })
  })

  it('reads the budget and the repeats, and leaves out a repeat that is not an object', () => {
    const out = run({ path: { scenario: 's', budget: { tool_calls: 12, max_tool_calls: 200, minutes: 0.2, max_minutes: 20, max_repeats: 5, repeats: [{ tool: 'Read', summary: 'CLAUDE.md', count: 2 }, 3] } } }).path!
    expect(out.budget).toMatchObject({ tool_calls: 12, minutes: 0.2, repeats: [{ tool: 'Read', summary: 'CLAUDE.md', count: 2 }] })
  })

  it('tolerates a session with no times, and lists that are not lists', () => {
    const out = run({ path: { scenario: 's', from: 5, to: null, checks: 'nope', blocked_calls: {}, log_lines: 'nope' } }).path!
    expect(out).toMatchObject({ from: null, to: null, checks: [], blocked_calls: [], log_lines: [0, 0] })
  })

  it('reads the earlier runs of a day, and leaves out an entry that is not an object', () => {
    expect(run({ history: [{ run_id: 'r0', started_at: '2026-11-22T07:00:00Z', phase: 'auto', at: '07:45' }, { run_id: 'r1' }, null] }).history).toEqual([
      { run_id: 'r0', started_at: '2026-11-22T07:00:00Z', phase: 'auto', at: '07:45' },
      { run_id: 'r1', started_at: '', phase: '', at: null },
    ])
  })

  it('makes the answer of Check the path whole', () => {
    expect(normalisePathOutcome({ ok: true, passed: false, report: '# Path check: s', result: { scenario: 's', checks: [{ id: 'a', passed: false }] } })).toMatchObject({ ok: true, passed: false, report: '# Path check: s', result: { scenario: 's', summary: { failed: 1 } } })
    expect(normalisePathOutcome({ ok: true })).toEqual({ ok: true, passed: false, report: '', result: null })
    expect(normalisePathOutcome(null)).toMatchObject({ passed: false, result: null })
  })
})

describe('the other answers', () => {
  it('makes lists out of nothing', () => {
    const meta = normaliseMeta({ scenarios: [{ name: 'practice', kind: 'shipped' }] })
    expect(meta.workflow).toEqual({ blocks: [], steps: [] })
    expect(meta.card).toEqual({})
    expect(meta.scenarios[0]).toEqual({ name: 'practice', about: '', csv_files: 0, trading_date: null })
    expect(normaliseMeta(null).scenarios).toEqual([])
    expect(normaliseActivity({})).toEqual({ events: [], next: 0 })
  })

  it('keeps the job card the server sends with the app, and reads a card that is not an object as none', () => {
    expect(normaliseMeta({ card: { owner: 'Ana Ruiz', job: { task: 'x' } } }).card).toEqual({ owner: 'Ana Ruiz', job: { task: 'x' } })
    expect(normaliseMeta({ card: 'nope' }).card).toEqual({})
    expect(normaliseMeta({ practice_day: 'practice', clock_utc: '07:45' })).toMatchObject({ practice_day: 'practice', clock_utc: '07:45' })
    expect(normaliseMeta(null)).toMatchObject({ practice_day: 'practice', clock_utc: null, owners: [] })
    expect(normaliseMeta({ owners: ['Broker', 'ATI', '', 4, null] }).owners).toEqual(['Broker', 'ATI'])
    expect(normaliseMeta({ card: [1] }).card).toEqual({})
    expect(normaliseMeta(null).card).toEqual({})
  })

  it('reads the outcome states and the owners the server sends, and nothing that is not a name', () => {
    expect(normaliseMeta({ states: ['completed', 'discrepancy', 3, ''], owners: ['Broker', null] })).toMatchObject({ states: ['completed', 'discrepancy'], owners: ['Broker'] })
    expect(normaliseMeta({}).states).toEqual([])
  })

  it('makes the two lists of the answer key whole, and says who wrote it and when, in the time of the story', () => {
    const key = normaliseAnswerKey({ expected_findings: [{ name: 'x', state: 'discrepancy' }], written: { by: 'Ana Ruiz', at: '2026-12-01T00:16:13Z', story_at: '07:50' } })
    expect(key.expected_findings[0]).toMatchObject({ name: 'x', item_ids_any: [] })
    expect(key.expected_reviews).toEqual([])
    expect(key.written).toEqual({ by: 'Ana Ruiz', at: '2026-12-01T00:16:13Z', story_at: '07:50' })
    expect(normaliseAnswerKey({ expected_findings: [] }).written).toBeNull()
    expect(normaliseAnswerKey(real.raw.answerKey).written).toMatchObject({ by: 'Ana Ruiz', story_at: '07:50' })
  })

  it('reads the board: each market with its status, the blockers with their file and line, and an item the agents have not looked into', () => {
    const board = normaliseBoard({
      at: '07:55', markets: [{ mic: 'XLON', name: 'London', status: 'not_ready', blockers: [{ item: '5:XLON_MD_Primary', text: 'Feed alert', file: 'alerts_check.csv', line: 2, owner: 'Platform Support', next_step: 'Check the primary feed', agent_note: 'Data may flow elsewhere', note_checked: true, looked_into: true, blocks: true }, { item: '3:UBS', text: 'Blank', file: 'borrow_check.csv', line: 5, owner: 'Broker' }] }, { mic: 'XTKS', status: 'a_status_from_the_future' }],
      borrow: [{ bank: 'UBS', state: 'missing_evidence', text: 'No answer yet' }], decisions: [{ market: 'XLON', decision: 'hold', by: 'Ben Okoye', at: '07:55', recorded_at: '2026-12-01T00:16:13Z' }, { market: 'XNAS', decision: 'maybe', by: 'x' }],
      agent: { state: 'ran', reason: 'These notes are from the saved run.', saved: true },
    })
    expect(board.markets[0]!.status).toBe('not_ready')
    expect(board.markets[0]!.blockers.map((b) => [b.item, b.line, b.looked_into, b.agent_note, b.note_checked, b.blocks])).toEqual([['5:XLON_MD_Primary', 2, true, 'Data may flow elsewhere', true, true], ['3:UBS', 5, false, null, false, false]])
    expect(board.markets[1]).toMatchObject({ name: 'XTKS', status: 'not_due_yet', blockers: [] })
    expect(board.decisions).toEqual([{ market: 'XLON', decision: 'hold', by: 'Ben Okoye', at: '07:55', recorded_at: '2026-12-01T00:16:13Z' }])
    expect(board.agent).toEqual({ state: 'ran', reason: 'These notes are from the saved run.', saved: true })
    // The agent stage is never read as having run when the server does not say so.
    expect(normaliseBoard(null)).toEqual({ at: '', markets: [], borrow: [], decisions: [], agent: { state: 'unavailable', reason: '', saved: false } })
    expect(normaliseBoard({ agent: { state: 'a_state_from_the_future', reason: 'x' } }).agent.state).toBe('unavailable')
  })

  it('reads the board the server really sent: a blocker beside an exception, and the agents not started', () => {
    const board = normaliseBoard(real.raw.board)
    const newYork = board.markets.find((m) => m.mic === 'XNAS')!
    expect(newYork.status).toBe('not_due_yet')
    expect(newYork.blockers.filter((b) => b.blocks).map((b) => b.item)).toEqual(['5:ENG-003', '6b:RI-000782', '10:ENG-003'])
    expect(newYork.blockers.filter((b) => !b.blocks).map((b) => b.item)).toEqual(['1:AAPL.OQ', '2:AAPL.OQ', '2b:MT-0004514'])
    expect(board.agent).toMatchObject({ state: 'not_started', saved: false })
    expect(board.markets.find((m) => m.mic === 'XETR')).toMatchObject({ status: 'ready_with_exceptions', blockers: [] })
  })

  it('reads a note only with the number check behind it: the server sends none, and says so, while the check has not passed on the findings as they are', () => {
    const blockers = (b: typeof real.board.saved) => b.markets.flatMap((m) => m.blockers)
    // The checks alone: nobody wrote about anything, and no note is checked.
    expect(blockers(real.board.checks).map((k) => [k.looked_into, k.note_checked, k.agent_note])).toEqual(blockers(real.board.checks).map(() => [false, false, null]))
    // The saved run, number check passed: every blocker is checked, and the notes are the agents' words.
    expect(blockers(real.board.saved).every((k) => k.note_checked && k.looked_into && typeof k.agent_note === 'string')).toBe(true)
    // After a setting moved: a note is held for the findings that moved, and none of the findings of the practice board is one of them.
    for (const board of [real.board.outOfDate, real.board.savedLate]) expect(blockers(board).every((k) => k.looked_into && k.note_checked && k.note_held === null && typeof k.agent_note === 'string')).toBe(true)
  })

  it('reads why a note is held, in the server\'s words, and none when the note is shown or the server says nothing', () => {
    const held = 'This note is out of date: it was written before a setting moved (the borrow limit was not set and is now 0.85). Run the agent again.'
    const board = normaliseBoard({ markets: [{ mic: 'XLON', blockers: [{ item: '3:J.P. Morgan', note_checked: false, note_held: held }, { item: '5:XLON_MD_Primary', note_checked: true, agent_note: 'A note.', note_held: '' }, { item: '1:X' }] }] })
    expect(board.markets[0]!.blockers.map((k) => k.note_held)).toEqual([held, null, null])
  })

  it('reads a decision of the board with the story time and the real time, and no role: the board does not send one', () => {
    expect(real.board.decided.decisions).toEqual([{ market: 'XLON', decision: 'hold', by: 'Tom Baker', at: '07:55', recorded_at: expect.stringMatching(RECORDED_AT) }])
  })

  it('reads the desk: each person with their role and whether they code, and what each role may decide', () => {
    const desk = normaliseDesk({ people: [{ name: 'Ana Ruiz', role: 'aomc_analyst', codes: true, set_at: '2026-12-01T00:14:50Z', story_at: '07:45' }, { name: 'Ben', role: 'engineer' }], roles: { aomc_analyst: { label: 'AOMC analyst', may: ['approve_drafts', 3] }, engineer: { may: [] } } })
    expect(desk.people).toEqual([{ name: 'Ana Ruiz', role: 'aomc_analyst', codes: true, set_at: '2026-12-01T00:14:50Z', story_at: '07:45' }, { name: 'Ben', role: 'engineer', codes: false, set_at: '', story_at: '' }])
    expect(desk.roles).toEqual({ aomc_analyst: { label: 'AOMC analyst', may: ['approve_drafts'] }, engineer: { label: 'engineer', may: [] } })
    expect(normaliseDesk(null)).toEqual({ people: [], roles: {} })
  })

  it('reads the controls as the server sends them, so a part the chapters have not set yet is empty', () => {
    expect(normaliseControls(null)).toEqual({ alert_levels: [], borrow_limit: null, locked_actions: [], owners: [], answer_key: { written: false, by: '' }, job_card: { ready_by: '', owner: '', deputy: '' } })
    const c = normaliseControls(real.raw.controls)
    expect(c.alert_levels).toEqual(['Critical', 'Error'])
    expect(c.borrow_limit).toBeNull()
    expect(c.locked_actions[0]).toEqual({ action: "Edit the morning's files", hook: "The morning's files are evidence as they arrived. Nobody edits them.", deny: 'Edit(/inputs/**)' })
    expect(c.owners[0]).toEqual({ route: 'borrow_broker_side', owner: 'Broker' })
    expect(c.answer_key).toEqual({ written: true, by: 'Ana Ruiz' })
    expect(c.job_card).toEqual({ ready_by: '', owner: 'Ana Ruiz', deputy: '' })
  })

  it('reads the borrow limit with the time of the story and the real time beside it, and no limit as none', () => {
    expect(real.controls.limit.borrow_limit).toEqual({ value: 0.85, set_by: 'Ana Ruiz', set_at: '07:46', recorded_at: expect.stringMatching(RECORDED_AT) })
    expect(normaliseControls({ borrow_limit: { value: null, set_by: '', set_at: '' } }).borrow_limit).toBeNull()
  })

  it('answers, when the saved run is loaded, what the run it leaves says: out of date is cite_passed false, for exactly two findings, when the limit was set first', () => {
    // Loaded in the clean state: the answers pass, and one line of the path check is missed on purpose.
    expect(real.raw.useSaved).toMatchObject({ ok: true, cite_passed: true, path_passed: false })
    expect(real.raw.useSaved.loaded).toContain('findings.json')
    expect(real.run.saved.citation_check?.status).toBe('pass')
    expect(real.run.saved.path!.checks.filter((c) => c.passed === false).map((c) => c.id)).toEqual(['read_before_claiming'])
    // Loaded after the limit was set: not passed, and the check says it is out of date, not wrong.
    expect(real.raw.useSavedLate).toMatchObject({ ok: true, cite_passed: false, path_passed: false })
    expect(real.run.savedLate.citation_check).toMatchObject({ status: 'out_of_date', failures: [] })
    expect(real.run.savedLate.citation_check!.out_of_date!.findings.map((f) => f.finding_id)).toEqual(['F-10', 'F-10G'])
    expect(real.run.savedLate.steps.find((s) => s.key === 'cite')).toMatchObject({ status: 'out_of_date', validation: { ok: true } })
  })

  it('reads the check of this machine: each line with its level, and the summary to paste', () => {
    const ready = normaliseReady({ checks: [{ key: 'python3', ok: true, level: 'ok', text: 'Python 3.11.' }, { key: 'guard', ok: false, level: 'fix', text: 'Run ./pm ready.' }, { key: 'claude', level: 'note', text: 'Claude Code 2.1.' }, { key: 'odd', ok: false, text: 'x' }, { key: 'plain', text: 'y' }], summary: 'NOT READY | fix: guard' })
    expect(ready.summary).toBe('NOT READY | fix: guard')
    expect(ready.checks.map((c) => [c.key, c.ok, c.level])).toEqual([['python3', true, 'ok'], ['guard', false, 'fix'], ['claude', false, 'note'], ['odd', false, 'fix'], ['plain', true, 'ok']])
    expect(normaliseReady(null)).toEqual({ checks: [], summary: '' })
  })

  it('reads a piece of the system: its path and its lines, and nothing that is not a line', () => {
    expect(normaliseSource({ path: 'config/thresholds.json', lines: ['{', '  "borrow": 1', 3, null] }, 'x')).toEqual({ path: 'config/thresholds.json', lines: ['{', '  "borrow": 1'] })
    expect(normaliseSource(null, 'asked.py')).toEqual({ path: 'asked.py', lines: [] })
  })

  it('reads a terminal page, and drops a chunk that is not a seq and some text', () => {
    const page = normaliseTerminal({ available: true, running: true, exit_code: null, next: 3, chunks: [{ seq: 1, data: 'a' }, { seq: 'x', data: 'b' }, { seq: 2 }] })
    expect(page).toEqual({ available: true, running: true, exit_code: null, command: null, next: 3, chunks: [{ seq: 1, data: 'a' }] })
    expect(normaliseTerminal({ available: true, running: true, pid: 4242, started_at: '2026-11-30T07:00:00Z' })).toMatchObject({ pid: 4242, started_at: '2026-11-30T07:00:00Z' })
    expect(normaliseTerminal({ available: true, running: true, command: 'claude' }).command).toBe('claude')
    expect(normaliseTerminal({ available: true, running: true, command: null }).command).toBeNull()
    expect(normaliseTerminal({ available: true, running: true, command: 'sh' }).command).toBeNull()
    expect(normaliseTerminal({ available: false }).available).toBe(false)
    expect(normaliseTerminal(null)).toMatchObject({ chunks: [], next: 0, running: false })
  })
})

describe('normaliseRun and the number check', () => {
  const run = (patch: object) => normaliseRun({ scenario: 's', version: 'v', ...patch }) as RunState

  it('reads the three results: a pass, a fail and out of date, and never a pass by omission', () => {
    expect(real.run.saved.citation_check).toMatchObject({ ok: true, status: 'pass', out_of_date: null, technical_failures: [] })
    expect(real.run.outOfDate.citation_check).toMatchObject({ ok: false, status: 'out_of_date', failures: [] })
    expect(run({ citation_check: { ok: false, failures: [{ rule: 3, where: 'F-1', message: 'says missing_evidence' }] } }).citation_check).toMatchObject({ ok: false, status: 'fail', failures: [{ rule: 3, where: 'F-1', message: 'says missing_evidence' }] })
    expect(run({ citation_check: {} }).citation_check).toMatchObject({ ok: false, status: 'fail' })
    expect(run({ citation_check: { ok: true } }).citation_check).toMatchObject({ ok: true, status: 'pass' })
    expect(run({ citation_check: { ok: true, status: 'out_of_date' } }).citation_check).toMatchObject({ ok: false, status: 'out_of_date' })
  })

  it('keeps the sentence, the settings that moved and the findings out of date', () => {
    const behind = real.run.outOfDate.citation_check!.out_of_date!
    expect(behind.sentence).toBe('The findings were written under other settings (the borrow limit was not set and is now 0.85), so 2 items no longer match the checks. Run the agent again.')
    expect(behind.settings).toEqual(['the borrow limit was not set and is now 0.85'])
    expect(behind.findings.map((f) => [f.finding_id, f.item_ids])).toEqual([['F-10', ['3:J.P. Morgan']], ['F-10G', ['3:Goldman Sachs']]])
    expect(behind.findings[0]!.problems).toEqual(['the engine said 3:J.P. Morgan was missing evidence when the findings were written and says discrepancy now'])
    expect(real.run.outOfDate.citation_check!.counts.findings_out_of_date).toBe(2)
  })

  it('keeps a finding that does not fit its format as a technical failure, and a draft that does not as a note', () => {
    const check = run({ citation_check: { ok: false, status: 'fail', technical_failures: [{ finding_id: 'F-3', state: 'technical_failure', skill: 'alerts-triage', problems: ['finding.facts must be a list'] }, 'x'], draft_format: [{ draft: 'ATI.md', problems: ['draft.found[3].sources has 0 items'] }] } }).citation_check!
    expect(check.technical_failures).toEqual([{ finding_id: 'F-3', skill: 'alerts-triage', problems: ['finding.facts must be a list'] }])
    expect(check.draft_format).toEqual([{ draft: 'ATI.md', problems: ['draft.found[3].sources has 0 items'] }])
    expect(real.run.saved.citation_check!.draft_format.length).toBeGreaterThan(0)
    expect(real.run.saved.citation_check!.status).toBe('pass')
  })

  it('reads the number check step as the server sends it: out of date is its own status, with its own sentence, and its check holds', () => {
    const cite = real.run.outOfDate.steps.find((s) => s.key === 'cite')!
    expect(cite.status).toBe('out_of_date')
    expect(cite.summary).toBe('The findings are out of date: they were written under other settings (the borrow limit was not set and is now 0.85), so 2 items no longer match the checks. Run the agent again.')
    expect(cite.validation).toMatchObject({ ok: true })
    expect(cite.validation!.detail).toMatch(/out of date, not wrong/)
    expect(real.run.outOfDate.steps.filter((s) => s.status === 'failed')).toEqual([])
    // A step is what the server says it is: nothing is rewritten after it.
    expect(run({ citation_check: { ok: false, status: 'out_of_date' }, steps: [{ n: 10, key: 'cite', status: 'failed', summary: 'x' }] }).steps[0]!.status).toBe('failed')
    expect(run({ citation_check: { ok: false, status: 'fail' }, steps: [{ n: 10, key: 'cite', status: 'failed', summary: 'x' }] }).steps[0]!.status).toBe('failed')
  })

  it('keeps the time a run judged the markets at, the rules it ran under, and the story time on a decision', () => {
    expect(real.run.checks.run).toMatchObject({ at: '07:45', clock_utc: '07:45', rules_version: '1', settings_fingerprint: expect.any(String) })
    expect(real.run.at1415.history.length).toBeGreaterThan(0)
    expect(real.run.at1415.history.every((h) => h.at === '07:45')).toBe(true)
    const decided = real.run.judged.drafts.find((d) => d.decision)!.decision!
    expect(decided).toMatchObject({ decision: 'approved', by: 'Ana Ruiz', story_at: '07:54', standing: 'current' })
    expect(decided.at).toMatch(RECORDED_AT)
  })

  it('reads each item with the rule that gave it its state, whether it is an open incident, and the IDs it was joined on', () => {
    const items = real.run.at1415.checks.flatMap((c) => c.items)
    const engine = items.find((i) => i.item_id === '10:ENG-003')!
    expect(engine).toMatchObject({ state: 'discrepancy', owner: 'ATI', incident: true, rule: { name: 'discrepancy' }, ids: { engine: ['ENG-003'], market: ['XNAS', 'XNYS'] } })
    expect(items.find((i) => i.item_id === '5:XLON_MD_Primary')).toMatchObject({ incident: false, owner: 'Platform Support' })
    expect(items.every((i) => Array.isArray(i.evidence) && typeof i.incident === 'boolean')).toBe(true)
  })
})

describe('normaliseRun and what the server says of the agents, the judge\'s marks and the people who decided', () => {
  const run = (patch: object) => normaliseRun({ scenario: 's', version: 'v', ...patch }) as RunState

  it('reads where the agent stage stands from the run itself, before the board is opened', () => {
    expect(real.run.none.agent).toEqual({ state: 'not_started', reason: 'The agents have not started, so these are the findings of code alone.', saved: false })
    expect(real.run.checks.agent).toMatchObject({ state: 'not_started', saved: false })
    expect(real.run.saved.agent).toEqual({ state: 'ran', reason: 'These notes are from the saved run: the agents did not run on this machine.', saved: true, at: expect.stringMatching(/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/) })   // the time the record was written
    expect(run({ agent: { state: 'off', reason: 'Switched off.' } }).agent).toEqual({ state: 'off', reason: 'Switched off.', saved: false })
    // A state the app does not know is never read as having run.
    expect(run({ agent: { state: 'a_state_from_the_future', reason: 'x' } }).agent.state).toBe('unavailable')
    expect(run({}).agent).toEqual({ state: 'unavailable', reason: '', saved: false })
    // The time of a record is kept when the server says it as text, and left out otherwise.
    expect(run({ agent: { state: 'unavailable', reason: 'x', at: '2026-12-01T20:16:20Z' } }).agent).toEqual({ state: 'unavailable', reason: 'x', saved: false, at: '2026-12-01T20:16:20Z' })
    expect(run({ agent: { state: 'unavailable', reason: 'x', at: 7 } }).agent).toEqual({ state: 'unavailable', reason: 'x', saved: false })
  })

  it('reads the judge\'s marks beside each draft, and null for a draft it has not marked', () => {
    expect(real.run.saved.drafts.every((d) => d.marks === null)).toBe(true)
    const marked = real.run.judged.drafts.find((d) => d.name === 'Broker.md')!.marks!
    expect(marked).toMatchObject({ sha256: real.run.judged.drafts.find((d) => d.name === 'Broker.md')!.sha256, status: 'graded', passed_all: true, errors: [] })
    expect(marked.results.length).toBeGreaterThan(0)
    expect(marked.results[0]).toMatchObject({ verdict: 'pass', votes: { pass: 2, fail: 0 }, unanimous: true })
    const odd = run({ drafts: [{ name: 'a.md', marks: { sha256: 'x', status: 'odd', results: [{ id: 'q', verdict: 'maybe' }] } }, { name: 'b.md', marks: 'nope' }] }).drafts
    expect(odd[0]!.marks).toMatchObject({ status: 'graded', passed_all: false, results: [{ id: 'q', verdict: 'split' }] })
    expect(odd[1]!.marks).toBeNull()
  })

  it('reads who decided with the role they had saved and the time of the story, on a draft and on a confirmation', () => {
    const approved = real.run.judged.drafts.find((d) => d.name === 'Broker.md')!.decision!
    expect(approved).toMatchObject({ decision: 'approved', by: 'Ana Ruiz', role: 'aomc_analyst', story_at: '07:54', standing: 'current' })
    expect(real.run.explained.explained[0]!.confirmation).toBeNull()
    expect(real.run.confirmed.explained[0]!.confirmation).toMatchObject({ decision: 'confirmed', by: 'Ana Ruiz', role: 'aomc_analyst', story_at: '07:54', current: true })
    // The record the server answers with, when the confirmation is made, says the same.
    expect(real.raw.confirmation.record).toMatchObject({ by: 'Ana Ruiz', role: 'aomc_analyst', story_at: '07:54', decision: 'confirmed' })
  })

  it('reads how often the stop check held the run, and sends nothing else of the canvas than its head, its flow line and its totals', () => {
    expect(real.run.saved.path!.stop_holds).toBe(0)
    expect(normalisePathOutcome({ result: { stop_holds: 3 } }).result!.stop_holds).toBe(3)
    expect(normalisePathOutcome({ result: {} }).result!.stop_holds).toBe(0)
    expect(Object.keys(real.run.saved.canvas!).sort()).toEqual(['cardHead', 'flow', 'totals'])
  })

  it('reads the path check as the server answers it again: over the saved run, one line missed on purpose, the same lines as the run keeps', () => {
    expect(real.path).toMatchObject({ ok: true, passed: false, result: { session: 'saved-practice-run', calls: 34, summary: { passed: 7, failed: 1, informational: 1 } } })
    expect(real.path.result!.checks).toEqual(real.run.saved.path!.checks)
    expect(real.path.result!.checks.filter((c) => c.passed === false).map((c) => c.id)).toEqual(['read_before_claiming'])
  })
})

describe('what the server says of a number check that is out of date', () => {
  it('reads the owners of each finding that is out of date, the one it was written for and the one the checks give it to now, and who gets each new item', () => {
    const behind = real.run.outOfDate.citation_check!.out_of_date!
    expect(behind.findings.map((f) => [f.finding_id, f.owners])).toEqual([['F-10', ['Broker', 'Execution desk']], ['F-10G', ['Broker', 'Execution desk']]])
    expect(behind.new_item_links).toEqual({})
    const odd = normaliseRun({ scenario: 's', version: 'v', citation_check: { status: 'out_of_date', out_of_date: { findings: [{ finding_id: 'F-1', owners: ['Broker', 7, ''] }, { finding_id: 'F-2' }], new_items: ['14:XNAS'], new_item_links: { '14:XNAS': { owners: ['Execution desk', 7, ''] }, '14:XTKS': null, '14:XETR': { owners: [] }, '14:XLON': 3 } } } }) as RunState
    expect(odd.citation_check!.out_of_date!.findings.map((f) => f.owners)).toEqual([['Broker'], []])
    expect(odd.citation_check!.out_of_date!.new_item_links).toEqual({ '14:XNAS': { owners: ['Execution desk'] } })
    expect((normaliseRun({ scenario: 's', version: 'v', citation_check: { status: 'out_of_date', out_of_date: {} } }) as RunState).citation_check!.out_of_date!.new_item_links).toEqual({})
  })

  it('reads the note beside a draft that can be decided while others are out of date, and none beside a held draft or when nothing is out of date', () => {
    const [ati, broker] = real.run.outOfDate.drafts
    expect(ati!.out_of_date_note).toBe("2 other findings are out of date, because the borrow limit was not set and is now 0.85. Code found no tie to this draft (owner, names, figures, rows), so it can be decided. It did not judge the words: read it in full.")
    expect(ati!.blocked).toEqual([])
    expect(broker!.out_of_date_note).toBeNull()
    expect(broker!.blocked[0]).toMatch(/^This draft is out of date: F-10 and F-10G were written before a setting moved/)
    expect(real.run.judged.drafts.every((d) => d.out_of_date_note === null)).toBe(true)
    const odd = (normaliseRun({ scenario: 's', version: 'v', drafts: [{ name: 'a.md' }, { name: 'b.md', out_of_date_note: '' }, { name: 'c.md', out_of_date_note: 7 }] }) as RunState).drafts
    expect(odd.map((d) => d.out_of_date_note)).toEqual([null, null, null])
  })

  it('reads why a draft is held, line by line for each finding, and nothing for a draft that can be decided', () => {
    const [ati, broker, execution] = real.run.outOfDate.drafts
    expect(broker!.out_of_date_detail).toEqual([
      'F-10 (3:J.P. Morgan): the engine said 3:J.P. Morgan was missing evidence when the findings were written and says discrepancy now. It was written for Broker.',
      'F-10G (3:Goldman Sachs): the engine said 3:Goldman Sachs was missing evidence when the findings were written and says completed now. It was written for Broker.',
    ])
    expect(execution!.out_of_date_detail.map((l) => l.replace(/^(F-10G? \([^)]*\)).*$/, '$1'))).toEqual(['F-10 (3:J.P. Morgan)', 'F-10G (3:Goldman Sachs)'])
    expect(execution!.out_of_date_detail[0]).toMatch(/The checks give or gave its items to Execution desk\.$/)
    expect(ati!.out_of_date_detail).toEqual([])
    expect(real.run.judged.drafts.every((d) => d.out_of_date_detail.length === 0)).toBe(true)
    const odd = (normaliseRun({ scenario: 's', version: 'v', drafts: [{ name: 'a.md' }, { name: 'b.md', out_of_date_detail: ['One.', 7, null, 'Two.'] }, { name: 'c.md', out_of_date_detail: 'x' }] }) as RunState).drafts
    expect(odd.map((d) => d.out_of_date_detail)).toEqual([[], ['One.', 'Two.'], []])
  })

  it('reads on an approval that it was made while findings were out of date, with the settings and the items, and on no other decision', () => {
    const decided = real.run.decidedLate.drafts.find((d) => d.owner === 'ATI')!
    expect(decided.decision).toMatchObject({ decision: 'approved', by: 'Ana Ruiz', note: 'Read in full' })
    expect(decided.decision!.out_of_date).toEqual({ settings: ['the borrow limit was not set and is now 0.85'], items: ['3:J.P. Morgan', '3:Goldman Sachs'] })
    expect(real.run.judged.drafts.filter((d) => d.decision).every((d) => d.decision!.out_of_date === undefined)).toBe(true)
    const make = (out_of_date: unknown) => (normaliseRun({ scenario: 's', version: 'v', drafts: [{ name: 'a.md', decision: { decision: 'approved', by: 'Ana Ruiz', out_of_date } }] }) as RunState).drafts[0]!.decision!.out_of_date
    expect(make({ settings: ['a limit moved', 7], items: 'nope' })).toEqual({ settings: ['a limit moved'], items: [] })
    expect(make({ settings: [], items: [] })).toBeUndefined()
    expect(make('x')).toBeUndefined()
    expect(make(undefined)).toBeUndefined()
  })

  it('reads the time the agent stage was written, on the run and on the board, as the server sends it', () => {
    expect(real.run.saved.agent.at).toMatch(/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/)
    expect(real.board.saved.agent.at).toBe(real.run.saved.agent.at)
  })

  it('reads the rule that picked the session of the path check, and says nothing when the server does not', () => {
    expect(real.path.result!.session_rule).toBe("It is the day's agent run on record: the saved run.")
    expect(real.run.saved.path!.session_rule).toBe(real.path.result!.session_rule)
    expect(normalisePathOutcome({ result: {} }).result!.session_rule).toBe('')
  })

  it('keeps the score line the scorer gives for findings that are out of date, apart from the states that are right', () => {
    const lines = real.run.scoredLate.scorecard!.lines
    expect(lines.filter((l) => /^states/i.test(l.label)).map((l) => [l.label, l.got, l.of])).toEqual([['States right', 4, 5], ['States out of date', 1, 5]])
    expect(real.run.judged.scorecard!.lines.some((l) => /out of date/i.test(l.label))).toBe(false)
  })
})
