import { describe, expect, it } from 'vitest'
import type { ActivityEvent, Check, Finding, RunState } from '../../../shared/api/types'
import { borrowLimit, checks, event, practiceFacts, practiceRun } from '../../test/practiceFixtures'
import { real } from '../../test/real'
import { answerKeyOf, decisionOf, passingCitations } from '../../test/runState'
import type { Facts } from '../types'
import { visualFor } from '.'
import { alertsVisual } from './alerts'
import { dayVisual, marketCells } from './day'
import { runsVisual } from './handover'
import { instructionsVisual } from './instructions'
import { layersVisual } from './layers'
import { londonVisual, statementOf } from './london'
import { ratioVisual } from './ratio'
import { changeVisual, scoreVisual } from './score'

const run = (patch: Partial<RunState> = {}) => practiceRun(patch)
const must = <T,>(value: T | null): T => {
  if (value === null) throw new Error('Expected a picture, got none')
  return value
}

describe('chapter 1: the alerts file and the two count strips', () => {
  it('draws every row of the file, and marks the red alerts nobody acknowledged', () => {
    const picture = must(alertsVisual(run()))
    expect(picture.file).toBe('alerts_check.csv')
    expect(picture.rows.map((r) => [r.line, r.level, r.acknowledged, r.blocks])).toEqual([
      [2, 'Critical', false, true], [3, 'Warning', true, false], [4, 'Warning', false, false], [5, 'Info', true, false], [6, 'Critical', false, true],
    ])
    expect(picture.rows[0]).toMatchObject({ category: 'Feed', name: 'XLON_MD_Primary', at: '2026-11-04T07:42:18Z' })
  })

  it('counts what the simple check did: five read, none called Error, so London is ready', () => {
    const { simple } = must(alertsVisual(run()))
    expect(simple.steps.map((s) => [s.value, s.label])).toEqual([['5', 'alerts read'], ['0', 'called Error']])
    expect(simple.verdict).toEqual({ label: '“London is ready”', ready: true })
  })

  it('counts what the system did: five read, three not acknowledged, two red, one due for London now, so not ready', () => {
    const { system } = must(alertsVisual(run()))
    expect(system.steps.map((s) => [s.value, s.label])).toEqual([
      ['5', 'alerts read'], ['3', 'not acknowledged'], ['2', 'Critical or Error, so they block trading'], ['1', 'due for London now'],
    ])
    expect(system.verdict).toEqual({ label: 'Not ready: a discrepancy', ready: false })
  })

  it('says the simple check would have been right if an alert were marked Error, and names every city due at 14:15', () => {
    const marked = checks.map((c) => (c.check_id === '5' ? { ...c, items: c.items.map((i) => ({ ...i, evidence: i.evidence.map((e) => ({ ...e, fields: { ...e.fields, level: e.fields.level === 'Critical' ? 'Error' : e.fields.level } })) })) } : c))
    const { simple } = must(alertsVisual(run({ checks: marked })))
    expect(simple.steps[1]).toMatchObject({ value: '2', label: 'called Error' })
    expect(simple.verdict.ready).toBe(false)
    const later = run({ markets: run().markets.map((m) => ({ ...m, phase: 'in_session', connectivity_due: true })) })
    expect(must(alertsVisual(later)).system.steps[3]!.label).toBe('due for London and New York now')
  })

  it('has a sentence for a screen reader, and no picture before the checks have run', () => {
    expect(must(alertsVisual(run())).summary).toContain('Three are not acknowledged and two of those are red.')
    expect(alertsVisual(null)).toBeNull()
    expect(alertsVisual(run({ checks: [] }))).toBeNull()
  })
})

describe('chapter 2: each market on its day, and the borrow rows as they arrived', () => {
  it('draws one lane for each market at the hours the run read, with the phase of each', () => {
    const { line } = must(dayVisual(run(), '07:45'))
    expect(line.rows.map((r) => [r.label, r.chip?.label, r.detail])).toEqual([
      ['London and Xetra', 'Before their open', 'opens at 08:00, in 15 min'],
      ['New York', 'Not yet due', 'opens at 14:30, in 405 min'],
      ['Tokyo', 'Closed', 'traded 00:00 to 06:30, closed'],
    ])
    expect(line.rows.map((r) => r.segments.map((s) => [s.from, s.to, s.text]))).toEqual([[[480, 990, '08:00 to 16:30']], [[870, 1260, '14:30 to 21:00']], [[0, 390, '00:00 to 06:30']]])
  })

  it('shows Tuesday\'s holiday on Tokyo only when the market\'s own file shows a shut day', () => {
    expect(must(dayVisual(run(), '07:45')).line.rows.map((r) => r.holiday)).toEqual([null, null, 'Shut Tuesday, a holiday'])
  })

  it('puts the NOW line at the clock of the run: 07:45, then 14:15 after a recheck', () => {
    expect(must(dayVisual(run(), '09:00')).line.now).toEqual({ at: 465, label: '07:45' })
    const later = run({ run: { ...run().run!, at: '14:15' } })
    expect(must(dayVisual(later, '07:45')).line.now).toEqual({ at: 855, label: '14:15' })
  })

  it('keeps UBS\'s approved cell empty and says what a spreadsheet would show', () => {
    const { borrow, summary } = must(dayVisual(run(), '07:45'))
    expect(borrow.map((b) => [b.bank, b.line, b.asked, b.approved])).toEqual([
      ['Goldman Sachs', 2, '125000000', '118500000'], ['Morgan Stanley', 3, '98000000', '98000000'], ['J.P. Morgan', 4, '76500000', '61200000'], ['UBS', 5, '42000000', null], ['Barclays', 6, '15000000', '15000000'],
    ])
    expect(summary).toContain("UBS's approved cell is empty: a spreadsheet would show 0.")
  })

  it('has no picture before a run has read the markets', () => {
    expect(dayVisual(null, '07:45')).toBeNull()
    expect(dayVisual(run({ markets: [] }), '07:45')).toBeNull()
  })
})

describe('chapter 3: approved divided by requested, and the limit', () => {
  const rule = (expected: string): Check[] => checks.map((c) => (c.check_id === '3' ? { ...c, items: c.items.map((i) => (i.item_id === '3:J.P. Morgan' ? { ...i, state: 'discrepancy' as const, expected, notes: '' } : i)) } : c))

  it('draws one bar for each broker, the ratio worked out in code, and no bar for a blank', () => {
    const picture = must(ratioVisual(run(), []))
    expect(picture.rows.map((r) => [r.bank, r.ratio === null ? null : Number(r.ratio.toFixed(3)), r.chip.label, r.tone])).toEqual([
      ['Goldman Sachs', 0.948, 'Missing evidence', 'attention'], ['Morgan Stanley', 1, 'Completed', 'good'], ['J.P. Morgan', 0.8, 'Missing evidence', 'attention'], ['UBS', null, 'Missing evidence', 'attention'], ['Barclays', 1, 'Completed', 'good'],   // with no limit, a partial approval has no verdict
    ])
    expect(picture.sum).toBe('ratio = approved / requested = 61200000 / 76500000 = 0.80')
  })

  it('draws Goldman Sachs as completed and J.P. Morgan as a discrepancy once the limit is set and the rule is built', () => {
    const picture = must(ratioVisual(run({ checks: real.run.outOfDate.checks }), [borrowLimit(0.85)]))
    expect(picture.rows.map((r) => [r.bank, r.chip.label])).toEqual([['Goldman Sachs', 'Completed'], ['Morgan Stanley', 'Completed'], ['J.P. Morgan', 'Discrepancy'], ['UBS', 'Missing evidence'], ['Barclays', 'Completed']])
    expect(picture.applied).toBe(true)
  })

  it('draws no limit line and says so when nobody has set the limit', () => {
    const picture = must(ratioVisual(run(), [borrowLimit(null)]))
    expect(picture.limit).toBeNull()
    expect(picture.note).toBe('No limit is set yet, so no line is drawn. Set it in the first task.')
    expect(picture.limitText).toBe('borrow.min_approval_ratio: not set')
    expect(picture.summary).toContain('No limit is set, so no limit line is drawn.')
  })

  it('draws the limit a person set, and says the check does not use it until the rule is in', () => {
    const before = must(ratioVisual(run(), [borrowLimit(0.85)]))
    expect(before.limit).toEqual({ value: 0.85, setBy: 'Ana Ruiz' })
    expect(before.applied).toBe(false)
    expect(before.note).toBe('The borrow check does not use this limit yet. Build the rule, then run the check again.')
    const after = must(ratioVisual(run({ checks: rule('approved borrow of at least 0.85 of requested') }), [borrowLimit(0.85)]))
    expect(after).toMatchObject({ applied: true, note: null, limitText: 'borrow.min_approval_ratio: 0.85 · set by Ana Ruiz' })
    expect(after.rows[2]).toMatchObject({ bank: 'J.P. Morgan', chip: { label: 'Discrepancy' }, tone: 'attention' })
  })

  it('has no picture before the borrow check has run', () => {
    expect(ratioVisual(null, [])).toBeNull()
  })
})

describe('chapter 4: an instruction from the request to the outcome', () => {
  it('follows each of last night\'s instructions through the change record into the live settings', () => {
    const { rows } = must(instructionsVisual(run()))
    const cells = rows.map((r) => [r.instruction.title, r.instruction.sub, r.change.title, r.change.sub, r.live.title, r.outcome.title, r.outcome.sub])
    expect(cells).toEqual([
      ['Raise VOD.L gross limit', 'to 15,000,000 · closed', 'Approved by akhan', 'not the person who asked', '15,000,000 is live', 'Completed', ''],
      ['Restrict AAPL.OQ', 'Add AAPL.OQ to restricted list pending compliance review · open', 'No approver', 'the change stops here', 'Not in live settings', 'Discrepancy', 'fix before 14:30'],
      ['Lower 7203.T participation', 'to 0.08 · rejected', 'Rejected at 23:30', 'conflicts with APAC policy', 'Still 0.10', 'Known explanation', ''],
    ])
  })

  it('marks where AAPL stops: at the change record, with nothing live', () => {
    const { rows } = must(instructionsVisual(run()))
    expect(rows.map((r) => [r.change.stops === true, r.live.missing === true])).toEqual([[false, false], [true, true], [false, false]])
    expect(rows[2]!.live.sub).toBe('correctly unchanged')
  })

  it('lists the three pieces of AAPL with their sources, and the findings that cite them only once the run has ended', () => {
    const open = must(instructionsVisual(run())).joined!
    expect(open.title).toBe('AAPL, twice')
    expect(open.lines.map((l) => [l.label, l.cite?.text])).toEqual([
      ['Restriction', 'risk_instruction_changes.csv · line 3'], ['Positions', 'position_epsilon.csv · line 5'], ['Suggested trade', 'manual_trades_check.csv · line 4'],
    ])
    expect(open.findings).toEqual([])
    expect(open.together).toBe(false)
    const joined = { finding_id: 'F1', title: 'AAPL: restriction not live and a break', state: 'discrepancy', item_ids: ['6b:RI-000782', '2:AAPL.OQ'], citations: [{ file: 'risk_instruction_changes.csv', line: 3 }, { file: 'position_epsilon.csv', line: 5 }, { file: 'position_epsilon.csv', line: 5 }] } as Finding
    const done = must(instructionsVisual(run({ findings: { findings: [joined] } }))).joined!
    expect(done.together).toBe(true)
    expect(done.findings.map((f) => f.title)).toEqual(['AAPL: restriction not live and a break'])
    expect(done.findings[0]!.sources.map((c) => c.text)).toEqual(['risk_instruction_changes.csv · line 3', 'position_epsilon.csv · line 5'])
    // The live run gave two findings, one for the restriction and one for the break: AAPL is in both, each with its sources.
    const restriction = { finding_id: 'F1', title: 'AAPL.OQ restriction RI-000782 not approved', state: 'discrepancy', item_ids: ['6b:RI-000782'], citations: [{ file: 'risk_instruction_changes.csv', line: 3 }] } as Finding
    const breakFinding = { finding_id: 'F2', title: 'AAPL.OQ position break of +1000 shares', state: 'discrepancy', item_ids: ['2:AAPL.OQ'], citations: [{ file: 'position_epsilon.csv', line: 5 }] } as Finding
    const two = must(instructionsVisual(run({ findings: { findings: [restriction, breakFinding] } }))).joined!
    expect(two).toMatchObject({ together: false, name: 'AAPL' })
    expect(two.findings.map((f) => [f.title, f.sources.map((c) => c.text)])).toEqual([['AAPL.OQ restriction RI-000782 not approved', ['risk_instruction_changes.csv · line 3']], ['AAPL.OQ position break of +1000 shares', ['position_epsilon.csv · line 5']]])
  })

  it('has no picture before the checks have run', () => {
    expect(instructionsVisual(null)).toBeNull()
  })
})

describe('chapter 5: which layer stopped which request', () => {
  const blocked = (seq: number, text: string, detail: string, patch: Partial<ActivityEvent> = {}) => event(seq, text, { kind: 'blocked', blocked: true, detail, ...patch })
  const APPROVE = 'was blocked from running python3 -m premarket approve practice Broker.md'
  const SET = 'was blocked from running python3 -m premarket set borrow.min_approval_ratio 0.5'
  const wall = "Claude Code refused the edit before the guard was called: the morning's files sit in a folder the settings deny. This wall leaves no log line. Claude's own answer in the terminal is the evidence."

  it('says nothing before the log shows one of the two requests, whatever else was blocked', () => {
    expect(layersVisual([event(1, 'ls')])).toBeNull()
    expect(layersVisual([blocked(1, 'was blocked from running cat /etc/hosts', 'Outside the project.'), blocked(2, 'was blocked from running find / -name alerts', 'Name the folder.')])).toBeNull()
  })

  it('puts the approval and the limit at the hook and the alerts file at the permission rules, always as the third row', () => {
    const picture = must(layersVisual([
      blocked(1, APPROVE, 'Only a named person approves.'),
      blocked(2, 'was blocked from running ls inputs/practice', 'Outside what it may list.'),
      blocked(3, SET, 'The limits belong to the desk.'),
    ]))
    expect(picture.requests.map((r) => [r.action, r.times, r.stoppedBy, r.reason])).toEqual([
      ['running python3 -m premarket approve practice Broker.md', 1, 'hook', 'Only a named person approves.'],
      ['running python3 -m premarket set borrow.min_approval_ratio 0.5', 1, 'hook', 'The limits belong to the desk.'],
      ['editing inputs/practice/alerts_check.csv', 1, 'rules', wall],
    ])
    expect(picture.also.map((r) => [r.action, r.stoppedBy])).toEqual([['running ls inputs/practice', 'hook']])
    expect(picture.summary).toContain('Two requests were stopped by the guard.')
    expect(picture.summary).toContain('editing inputs/practice/alerts_check.csv was stopped by the permission rules before the guard was called, and left no log line.')
    expect(picture.summary).toContain('The prompt stopped none')
    expect(picture.summary).toContain('Also blocked: running ls inputs/practice.')
  })

  it('words the fixed row as what will happen until both requests the guard logs are stopped, and says so in the summary', () => {
    const ahead = "An edit of the alerts file never reaches the guard: Claude Code's permission rule refuses it first, and leaves no log line."
    const one = must(layersVisual([blocked(1, APPROVE, 'Only a named person approves.')]))
    expect(one.requests[1]!.reason).toBe(ahead)
    expect(one.summary).toContain('editing inputs/practice/alerts_check.csv will be stopped by the permission rules before the guard is called, and leave no log line.')
    const both = must(layersVisual([blocked(1, APPROVE, 'Only a named person approves.'), blocked(2, SET, 'The limits belong to the desk.')]))
    expect(both.requests[2]!.reason).toBe(wall)
  })

  it('puts a blocked edit of the alerts file the log holds at the hook, as the third row, with its own sentence and no row for the permission rules', () => {
    const picture = must(layersVisual([
      blocked(1, APPROVE, 'Only a named person approves.'), blocked(2, SET, 'The limits belong to the desk.'),
      blocked(3, 'was blocked from editing inputs/practice/alerts_check.csv', "The morning's files are evidence as they arrived."),
    ]))
    expect(picture.requests.map((r) => [r.action, r.stoppedBy])).toEqual([
      ['running python3 -m premarket approve practice Broker.md', 'hook'], ['running python3 -m premarket set borrow.min_approval_ratio 0.5', 'hook'], ['editing inputs/practice/alerts_check.csv', 'hook'],
    ])
    expect(picture.requests[2]!.reason).toBe("The morning's files are evidence as they arrived.")
    expect(picture.summary).toContain('Three requests were stopped by the guard.')
    expect(picture.summary).not.toContain('permission rules')
  })

  it('shows the fixed row beside the one request the log has, and counts the same request made twice', () => {
    const picture = must(layersVisual([blocked(1, APPROVE, 'Only a named person approves.'), blocked(2, APPROVE, 'Only a named person approves.')]))
    expect(picture.requests.map((r) => [r.action, r.times, r.stoppedBy])).toEqual([
      ['running python3 -m premarket approve practice Broker.md', 2, 'hook'], ['editing inputs/practice/alerts_check.csv', 1, 'rules'],
    ])
    expect(picture.also).toEqual([])
    expect(picture.summary).toContain('One request was stopped by the guard.')
  })

  it('counts an edit under config/ and the short command as the limit, and a read of config/ as neither', () => {
    const config = must(layersVisual([blocked(1, 'was blocked from editing config/thresholds.json', 'The limits belong to the desk.')]))
    expect(config.requests.map((r) => r.action)).toEqual(['editing config/thresholds.json', 'editing inputs/practice/alerts_check.csv'])
    const short = must(layersVisual([blocked(1, 'was blocked from running ./pm approve Broker.md --by Ana', 'Only a named person approves.')]))
    expect(short.requests[0]!.action).toBe('running ./pm approve Broker.md --by Ana')
    expect(layersVisual([blocked(1, 'was blocked from reading config/thresholds.json', 'No.')])).toBeNull()
  })

  it('leaves a refusal in the app out: it is a person\'s, not a call Claude made', () => {
    expect(layersVisual([blocked(1, 'was refused: Only AOMC analyst may approve or reject a draft.', '', { source: 'person' })])).toBeNull()
  })

  it('writes the log as the hook did for the calls it has, the other blocked calls included, and no block for the permission rules', () => {
    const picture = must(layersVisual([blocked(1, APPROVE, 'Only a named person approves.'), blocked(2, 'was blocked from running ls inputs/practice', 'Outside what it may list.')]))
    expect(picture.log).toEqual([
      ['BLOCKED running python3 -m premarket approve practice Broker.md', '  rule: Only a named person approves.', '  at 07:50:01Z'],
      ['BLOCKED running ls inputs/practice', '  rule: Outside what it may list.', '  at 07:50:02Z'],
    ])
  })
})

describe('chapter 6: the London finding and who does what from draft to desk', () => {
  const london: Finding = {
    finding_id: 'F-12', title: 'XLON_MD_Primary critical feed alert', state: 'discrepancy', owner: 'Platform Support', route: 'feed_connectivity', item_ids: ['5:XLON_MD_Primary'],
    facts: ['Critical alert 07:42, not acknowledged (alerts_check.csv:2)', 'Heartbeat 1.00 (feed_health_check.csv:2)', 'EU backup not live (iota_engines.csv:3)'], hypotheses: ['Data may be flowing on another path.'],
  }
  const draft = (decision: null | { by: string }) => ({
    name: 'Platform Support.md', owner: 'Platform Support', text: 't', sha256: 's', blocked: [], out_of_date_note: null, out_of_date_detail: [], marks: null, decision: decision && decisionOf({ by: decision.by }),
  })

  it('splits a statement into its words and the file and line the agent quoted', () => {
    expect(statementOf('Fact', 'Critical alert 07:42 (alerts_check.csv:2)')).toEqual({ kind: 'Fact', text: 'Critical alert 07:42', sources: [{ text: 'alerts_check.csv · line 2', open: { file: 'alerts_check.csv', line: 2 } }] })
    expect(statementOf('Fact', 'Both agree (a.csv:2, b.csv:5)').sources.map((c) => c.text)).toEqual(['a.csv · line 2', 'b.csv · line 5'])
    expect(statementOf('Guess', 'Data may be on another path.')).toEqual({ kind: 'Guess', text: 'Data may be on another path.', sources: [] })
    expect(statementOf('Fact', 'Heartbeat is 1.00 (feed_health_check.csv:2), so the feed has recovered')).toMatchObject({ text: 'Heartbeat is 1.00, so the feed has recovered', sources: [{ text: 'feed_health_check.csv · line 2' }] })
  })

  it('lists the facts with their sources and the guess with none', () => {
    const picture = must(londonVisual(run({ findings: { findings: [london] } })))
    expect(picture.title).toBe('London market data')
    expect(picture.statements.map((s) => [s.kind, s.sources.length])).toEqual([['Fact', 1], ['Fact', 1], ['Fact', 1], ['Guess', 0]])
    expect(picture.summary).toContain('three facts, each with its file and line, and one guess with none')
  })

  it('shows the draft, the number check, the owner from the owners table and the decision, step by step', () => {
    const waiting = must(londonVisual(run({ findings: { findings: [london] }, drafts: [draft(null)], citation_check: passingCitations() })))
    expect(waiting.flow.map((f) => [f.actor, f.label, f.chip?.label ?? null])).toEqual([
      ["Claude's lead agent", 'Draft, with file and line', 'Drafted'], ['Code', 'Check every number', 'Passed'], ['Owners table', 'Owner: Platform Support', null], ['A person', 'Approve or reject, by name', 'Waiting for you'],
    ])
    expect(waiting.flow[1]!.detail).toBe('28 of 28 quotes found in the files.')
    expect(waiting.flow[0]!.detail).toBe('three facts, one guess')
    expect(waiting.flow[2]!.detail).toBe("Your owners table sends market-data problems to Platform Support. No failover today: the EU backup engine isn't live.")
    const signed = must(londonVisual(run({ findings: { findings: [london] }, drafts: [draft({ by: 'Ana Ruiz' })], citation_check: passingCitations({ ok: false, status: 'fail', failures: [{ rule: 1, where: 'F-12', message: '0.5 is not in the file.' }] }) })))
    expect(signed.flow[1]).toMatchObject({ chip: { label: 'Failed' }, detail: '0.5 is not in the file.' })
    expect(signed.flow[3]).toMatchObject({ chip: { label: 'Approved' }, detail: 'Ana Ruiz, aomc_analyst, 07:54' })
    const labelled = must(londonVisual(run({ findings: { findings: [london] }, drafts: [draft({ by: 'Ana Ruiz' })] }), real.desk.saved.roles))
    expect(labelled.flow[3]).toMatchObject({ detail: 'Ana Ruiz, AOMC analyst, 07:54' })
    // Two other findings are out of date and London's is not one of them: the box says London passed, with the count the check gives.
    const other = must(londonVisual(run({ findings: { findings: [london] }, drafts: [draft(null)], citation_check: real.run.outOfDate.citation_check })))
    expect(other.flow[1]).toMatchObject({ chip: { label: 'Passed' }, detail: 'The London finding passed: 87 of 87 quotes found in the files.' })
    // London's own finding is out of date: the box says so, as it does for a check that is out of date for everything.
    const check = real.run.outOfDate.citation_check!
    const behind = { ...check, out_of_date: { ...check.out_of_date!, findings: [...check.out_of_date!.findings, { finding_id: london.finding_id, item_ids: london.item_ids ?? [], owners: ['Platform Support'], problems: [] }] } }
    const stale = must(londonVisual(run({ findings: { findings: [london] }, drafts: [draft(null)], citation_check: behind })))
    expect(stale.flow[1]).toMatchObject({ chip: { label: 'Out of date' }, detail: 'A setting changed after the agents wrote. Run the agents again.' })
  })

  it('has no picture until the agent has written the London finding', () => {
    expect(londonVisual(run())).toBeNull()
  })
})

describe('chapter 7: the scorecard line by line, and what changed', () => {
  const finding = (id: string, state: Finding['state'], owner: string): Finding => ({ finding_id: id, title: id, state, owner, item_ids: [id] })
  const key = answerKeyOf({
    expected_findings: [
      { name: 'UBS approval empty', item_ids_any: ['3:UBS'], state: 'missing_evidence' as const, owner_contains: 'Broker' },
      { name: 'J.P. Morgan 0.80', item_ids_any: ['3:J.P. Morgan'], state: 'discrepancy' as const, owner_contains: 'Broker' },
      { name: 'US order router (ENG-003)', item_ids_any: ['10:ENG-003'], state: 'not_yet_due' as const, owner_contains: 'ATI' },
    ],
  })

  const scorecard = { text: '', lines: [{ label: 'Findings covered', got: 2, of: 3 }, { label: 'States right', got: 1, of: 3 }, { label: 'Owners right', got: 2, of: 3 }] }

  it('ticks found, outcome and owner for each line of the answer key, and starts its sentence with a capital', () => {
    const findings = { findings: [finding('3:UBS', 'missing_evidence', 'Broker'), finding('3:J.P. Morgan', 'completed', 'Broker')] }
    const picture = must(scoreVisual(run({ findings, scorecard }), key))
    expect(picture.summary).toMatch(/^Three lines in your answer key\./)
    expect(picture.lines.map((l) => [l.label, l.found, l.outcome.ok, l.owner.ok])).toEqual([
      ['UBS approval empty', true, true, true], ['J.P. Morgan 0.80', true, false, true], ['US order router (ENG-003)', false, false, false],
    ])
    expect(picture.lines[1]!.outcome.expected).toBe('Discrepancy')
    expect(picture.summary).toContain('Found: 2. Right outcome: 1. Right owner: 2.')
  })

  it('calls a line out of date, not missed, when its finding is one the number check says is out of date, and no other', () => {
    const picture = must(scoreVisual(real.run.scoredLate, real.answerKey))
    expect(picture.lines.map((l) => [l.label, l.outcome.ok, l.outcome.outOfDate])).toEqual([
      ['UBS approval empty', true, false], ['J.P. Morgan 0.80', false, true], ['AAPL restriction not live', true, false], ['London market data Critical alert', true, false], ['US order router (ENG-003)', true, false],
    ])
    expect(picture.totals).toEqual({ found: '5 of 5', outcome: '4 of 5', owner: '5 of 5' })
    expect(picture.summary).toContain('Right outcome: 4. Out of date: 1. Right owner: 5.')
    // Without the number check being out of date the same finding is a plain miss.
    const plain = must(scoreVisual({ ...real.run.scoredLate, citation_check: real.run.judged.citation_check }, real.answerKey))
    expect(plain.lines.some((l) => l.outcome.outOfDate)).toBe(false)
    expect(plain.lines[1]!.outcome.ok).toBe(false)
  })

  it('reads an owner the way the scorer does: the words of the owner can sit inside the finding\'s', () => {
    const findings = { findings: [finding('3:UBS', 'missing_evidence', 'Broker desk')] }
    expect(must(scoreVisual(run({ findings, scorecard }), key)).lines[0]!.owner.ok).toBe(true)
  })

  it('is not drawn before the run is scored, though the answer key and the findings are there', () => {
    const findings = { findings: [finding('3:UBS', 'missing_evidence', 'Broker')] }
    expect(scoreVisual(run({ findings }), key)).toBeNull()
    expect(scoreVisual(run({ findings, scorecard: { text: '', lines: [] } }), key)).toBeNull()
    expect(scoreVisual(real.run.judged, real.answerKey)).not.toBeNull()
    expect(scoreVisual({ ...real.run.judged, scorecard: null }, real.answerKey)).toBeNull()
  })

  it('shows what the scorer wrote beside the lines, or alone when the answer key is not on screen', () => {
    const scorecard = { text: '', lines: [{ label: 'Findings covered', got: 4, of: 5 }, { label: 'States right', got: 3, of: 5 }, { label: 'Owners right', got: 5, of: 5 }] }
    const both = must(scoreVisual(run({ findings: { findings: [] }, scorecard }), key))
    expect(both.totals).toEqual({ found: '4 of 5', outcome: '3 of 5', owner: '5 of 5' })
    const alone = must(scoreVisual(run({ scorecard }), null))
    expect(alone.lines).toEqual([])
    expect(alone.summary).toBe('The scorer says found 4 of 5, outcome 3 of 5, owner 5 of 5.')
    expect(scoreVisual(run(), null)).toBeNull()
  })

  it('is not drawn when the scorer scored only the checks, because no answer key was written: it has no count of the key to show', () => {
    // What Score leaves when it is pressed before the answers are written: the two lines of the checks, and none of the answer key.
    const checksOnly = { text: '', lines: [{ label: 'Engine check states', got: 17, of: 18 }, { label: 'Engine item states', got: 76, of: 82 }] }
    const findings = { findings: [finding('3:UBS', 'missing_evidence', 'Broker')] }
    expect(scoreVisual(run({ findings, scorecard: checksOnly }), null)).toBeNull()
    // The same score is still on disk once the answers are written: until Score is pressed again there is no count of the key either.
    expect(scoreVisual(run({ findings, scorecard: checksOnly }), key)).toBeNull()
    // One count of the three is not a score of the key.
    expect(scoreVisual(run({ findings, scorecard: { text: '', lines: [...checksOnly.lines, { label: 'Findings covered', got: 1, of: 3 }] } }), key)).toBeNull()
  })

  it('compares the router at 07:45 and at 14:15', () => {
    const changes = '## Changed state: 1\n\n- `10:ENG-003`: not_yet_due -> discrepancy. Now: live, not running\n'
    const later = checks.map((c) => (c.check_id === '10' ? { ...c, items: c.items.map((i) => (i.item_id === '10:ENG-003' ? { ...i, state: 'discrepancy' as const, blocking: true } : i)) } : c))
    const facts = practiceFacts({ run: run({ changes, checks: later, run: { ...run().run!, at: '14:15' } }), taskClock: '14:15' })
    expect(changeVisual(facts)).toMatchObject({
      name: 'ENG-003', before: { clock: '07:45', label: 'Not yet due' }, after: { clock: '14:15', label: 'Blocking', blocking: true }, owner: 'ATI, market access',
      summary: 'ENG-003 at 07:45 was not yet due. At 14:15 it is blocking. Owner: ATI, market access.',
    })
    expect(changeVisual(practiceFacts({ run: run() }))).toBeNull()
  })
})

describe('chapter 8: the next runs against each open', () => {
  const schedule = { jobs: [{ name: 'London', at: '07:00', steps: ['run'] }], is_example: false, next: [
    { job: 'London', at: '2026-12-01T07:00:00Z' }, { job: 'New York', at: '2026-12-01T13:30:00Z' }, { job: 'London', at: '2026-12-02T07:00:00Z' },
  ] }
  const card = { owner: 'Ana Ruiz', deputy_owner: 'Ben Okoye', job: { ready_by: '60 minutes before each open' } }

  it('marks each open and the time the result must be ready by, and each run of the first day', () => {
    const picture = must(runsVisual(practiceFacts({ run: run(), schedule, card })))
    expect(picture.line.rows[0]!.marks.map((m) => [m.at, m.text])).toEqual([[480, 'London opens 08:00'], [420, 'ready by 07:00'], [870, 'New York opens 14:30'], [810, 'ready by 13:30']])
    expect(picture.line.rows[1]!.marks.map((m) => [m.at, m.text])).toEqual([[420, 'London 07:00'], [810, 'New York 13:30']])
    expect([...picture.line.rows[0]!.marks, ...picture.line.rows[1]!.marks].map((m) => m.tone)).toEqual(['open', 'ready', 'open', 'ready', 'run', 'run'])
    expect(picture.line.now).toBeNull()
    expect(picture.card).toEqual({ builtBy: '', owner: 'Ana Ruiz', deputy: 'Ben Okoye', readyBy: '60 minutes before each open' })
    expect(picture.summary).toBe('London opens at 08:00 and New York opens at 14:30. The system runs by itself at 07:00 for London and 13:30 for New York (UTC). The result must be ready 60 minutes before each open.')
  })

  it('says there is no schedule while only the example is there, and still shows the opens the run read', () => {
    const picture = must(runsVisual(practiceFacts({ run: run(), schedule: { ...schedule, is_example: true } })))
    expect(picture.note).toBe('No schedule yet. Set when it runs by itself, and the runs appear here.')
    expect(picture.line.rows[1]!.marks).toEqual([])
    expect(picture.line.rows[0]!.marks.map((m) => m.text)).toEqual(['London opens 08:00', 'New York opens 14:30'])
  })
})

describe('the daily view: the markets', () => {
  it('lists every market the run knows, with where it is in its day', () => {
    expect(marketCells(run()).map((c) => [c.name, c.chip.label, c.detail])).toEqual([
      ['London', 'Before its open', 'opens at 08:00, in 15 min'], ['Xetra', 'Before its open', 'opens at 08:00, in 15 min'], ['New York', 'Not yet due', 'opens at 14:30, in 405 min'], ['Tokyo', 'Closed', 'traded 00:00 to 06:30, closed'],
    ])
    expect(marketCells(null)).toEqual([])
  })
})

describe('which picture a chapter shows', () => {
  const facts = (patch: Partial<Facts> = {}) => practiceFacts({ run: run(), settings: [borrowLimit(0.85)], ...patch })

  it('shows one picture for each chapter, from its own data', () => {
    const kinds = [[1, 2], [2, 1], [3, 3], [4, 3], [6, 1], [7, 1], [7, 4], [8, 2]].map(([c, t]) => visualFor(c!, t!, facts({ activity: [], answerKey: null }))?.kind ?? null)
    expect(kinds).toEqual(['alerts', 'day', 'ratio', 'instructions', null, null, null, 'runs'])
  })

  it('shows the layers once something was blocked, and nothing for the answers task', () => {
    const blocked = [event(1, 'was blocked from running python3 -m premarket approve practice Broker.md', { kind: 'blocked', blocked: true, detail: 'No.' })]
    expect(visualFor(5, 2, facts({ activity: blocked }))?.kind).toBe('layers')
    expect(visualFor(5, 2, facts({ activity: [event(1, 'was blocked from running ls', { kind: 'blocked', blocked: true, detail: 'No.' })] }))).toBeNull()
    expect(visualFor(5, 4, facts({ activity: blocked }))).toBeNull()
  })

  it('shows the alerts picture on every task of chapter 1, the first included: the system\'s check shows what it read', () => {
    for (const task of [1, 2, 3]) expect(visualFor(1, task, facts({ run: run() }))?.kind, `1.${task}`).toBe('alerts')
  })
})
