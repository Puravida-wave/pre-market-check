import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Finding, RunState } from '../../../../shared/api/types'
import { alertsVisual } from '../../../happened/visuals/alerts'
import { dayVisual } from '../../../happened/visuals/day'
import { runsVisual } from '../../../happened/visuals/handover'
import { instructionsVisual } from '../../../happened/visuals/instructions'
import { layersVisual } from '../../../happened/visuals/layers'
import { londonVisual } from '../../../happened/visuals/london'
import { ratioVisual } from '../../../happened/visuals/ratio'
import { changeVisual, scoreVisual } from '../../../happened/visuals/score'
import type { Visual as Data } from '../../../happened/visuals/types'
import { borrowLimit, checks, event, practiceFacts, practiceRun } from '../../../test/practiceFixtures'
import { real } from '../../../test/real'
import { answerKeyOf, passingCitations } from '../../../test/runState'
import { Visual } from './Visual'

afterEach(() => cleanup())

const run = (patch: Partial<RunState> = {}) => practiceRun(patch)
const draw = (data: Data | null, onOpenFile = vi.fn()) => {
  if (data === null) throw new Error('no picture')
  render(<Visual data={data} onOpenFile={onOpenFile} />)
  return onOpenFile
}
/** What a screen reader hears first: the sentence that stands in for the drawing. */
const summary = () => document.querySelector('figure > p.sr-only')!.textContent

describe('every picture has a text alternative', () => {
  it('starts with a sentence for a screen reader, and keeps its tables and lists real', () => {
    draw(alertsVisual(run()))
    expect(summary()).toContain('The alerts file has five rows.')
    expect(screen.getAllByRole('table')).toHaveLength(1)
  })
})

describe('chapter 1', () => {
  it('draws the alerts file with the blocking rows marked, and the two strips, each arrow in the same item as the box it points to', () => {
    draw(alertsVisual(run()))
    const table = screen.getByRole('table')
    const rows = within(table).getAllByRole('row').slice(1)
    expect(rows).toHaveLength(5)
    expect(rows.filter((r) => r.hasAttribute('data-blocks')).map((r) => r.textContent)).toEqual([
      expect.stringContaining('XLON_MD_Primary'), expect.stringContaining('ENG-003'),
    ])
    expect(within(table).getAllByText('blocks')).toHaveLength(2)
    const simple = screen.getByRole('region', { name: 'What the simple check did' })
    expect(within(simple).getAllByRole('listitem').map((li) => li.textContent)).toEqual(['5alerts read', '→0called Error', '→“London is ready”'])
    const system = screen.getByRole('region', { name: 'What a check should do before it says all clear' })
    expect(within(system).getAllByRole('listitem').map((li) => li.textContent?.replace('→', ''))).toEqual(['5alerts read', '3not acknowledged', '2Critical or Error, so they block trading', '1due for London now', 'Not ready: a discrepancy'])
    // An arrow and what it points to wrap together: they are one item of the strip, with the result as the last one.
    for (const strip of [simple, system]) {
      const items = within(strip).getAllByRole('listitem')
      expect(items.slice(1).every((li) => li.querySelector('.strip-arrow') !== null && (li.querySelector('.strip-box, .strip-verdict') !== null)), strip.getAttribute('aria-label') ?? '').toBe(true)
      expect(items[0]!.querySelector('.strip-arrow')).toBeNull()
      expect(items[items.length - 1]!.querySelector('.strip-verdict')).not.toBeNull()
    }
  })
})

describe('chapter 2', () => {
  it('draws a lane for each market with its phase, a NOW line at the clock of the run, and Tokyo\'s holiday', () => {
    draw(dayVisual(run(), '07:45'))
    const lanes = screen.getByRole('region', { name: 'Each market on its own clock' })
    expect(within(lanes).getByText('London and Xetra')).toBeTruthy()
    expect(within(lanes).getByText('Before their open')).toBeTruthy()
    expect(within(lanes).getByText('Not yet due')).toBeTruthy()
    expect(within(lanes).getByText('Shut Tuesday, a holiday')).toBeTruthy()
    expect(within(lanes).getByText('NOW 07:45')).toBeTruthy()
  })

  it('shows UBS\'s approved cell as empty, with a spreadsheet\'s 0 beside it', () => {
    draw(dayVisual(run(), '07:45'))
    const ubs = screen.getByRole('row', { name: /UBS/ })
    expect(within(ubs).getByRole('img', { name: 'empty cell' })).toBeTruthy()
    expect(within(ubs).getByText('0')).toBeTruthy()
    expect(within(screen.getByRole('row', { name: /Barclays/ })).queryByRole('img', { name: 'empty cell' })).toBeNull()
    expect(within(screen.getByRole('row', { name: /Goldman/ })).getAllByText('118,500,000')).toHaveLength(2)
  })
})

describe('chapter 3', () => {
  const bar = (bank: string) => screen.getByText(bank).closest('li') as HTMLElement

  it('draws a bar for each broker, a dashed row for UBS, and the limit line with who set it', () => {
    draw(ratioVisual(run(), [borrowLimit(0.85)]))
    expect(within(bar('Goldman Sachs')).getByText('0.95')).toBeTruthy()
    expect(bar('J.P. Morgan').querySelector<HTMLElement>('.ratio-bar')!.style.width).toBe('80%')
    expect(within(bar('UBS')).getByText('No answer yet: no ratio is worked out')).toBeTruthy()
    expect(bar('UBS').querySelector('.ratio-bar')).toBeNull()
    expect(screen.getByText('Your limit, set by Ana Ruiz (0.85)')).toBeTruthy()
    expect(document.querySelector('.ratio-limit')).toBeTruthy()
    expect(screen.getByText(/does not use this limit yet/)).toBeTruthy()
  })

  it('draws no line and says so when the limit is unset, and shows the sum and the setting in code', () => {
    draw(ratioVisual(run(), [borrowLimit(null)]))
    expect(document.querySelector('.ratio-limit')).toBeNull()
    expect(screen.getByText(/No limit is set yet, so no line is drawn/)).toBeTruthy()
    expect(screen.getByText('ratio = approved / requested = 61200000 / 76500000 = 0.80')).toBeTruthy()
    expect(screen.getByText('borrow.min_approval_ratio: not set')).toBeTruthy()
  })
})

describe('chapter 4', () => {
  it('draws each instruction as a row of four boxes, and marks the one that stops', () => {
    draw(instructionsVisual(run()))
    const table = screen.getByRole('table', { name: 'Instruction, change record, live this morning, outcome' })
    const rows = within(table).getAllByRole('row').slice(1)
    expect(rows).toHaveLength(3)
    expect(rows[1]!.querySelectorAll('[data-stops]')).toHaveLength(2)
    expect(within(rows[1]!).getByText('No approver')).toBeTruthy()
    expect(within(rows[1]!).getByText('Not in live settings')).toBeTruthy()
    expect(rows[1]!.querySelector('[data-missing]')).toBeTruthy()
    expect(within(rows[2]!).getByText('Still 0.10')).toBeTruthy()
  })

  it('lists the pieces of AAPL with sources that open', () => {
    const open = draw(instructionsVisual(run()))
    const joined = screen.getByRole('region', { name: 'AAPL, twice' })
    expect(within(joined).getByText('Without it')).toBeTruthy()
    fireEvent.click(within(joined).getByRole('button', { name: 'Open position_epsilon.csv at line 5' }))
    expect(open).toHaveBeenCalledWith({ file: 'position_epsilon.csv', line: 5 })
  })

  it('says AAPL shows up in both findings, each with its sources, when the run gave two findings and no joined one', () => {
    const restriction = { finding_id: 'F1', title: 'AAPL.OQ restriction RI-000782 not approved', state: 'discrepancy', item_ids: ['6b:RI-000782'], citations: [{ file: 'risk_instruction_changes.csv', line: 3 }] } as Finding
    const breakFinding = { finding_id: 'F2', title: 'AAPL.OQ position break of +1000 shares', state: 'discrepancy', item_ids: ['2:AAPL.OQ'], citations: [{ file: 'position_epsilon.csv', line: 5 }] } as Finding
    const open = draw(instructionsVisual(run({ findings: { findings: [restriction, breakFinding] } })))
    const card = screen.getByRole('region', { name: 'AAPL, twice' })
    expect(within(card).getByText('In the findings')).toBeTruthy()
    expect(within(card).getByText('AAPL shows up in both findings, each with its sources.')).toBeTruthy()
    expect(within(card).queryByText('Joined')).toBeNull()
    expect(within(card).getByText('AAPL.OQ restriction RI-000782 not approved')).toBeTruthy()
    fireEvent.click(within(card).getAllByRole('button', { name: 'Open risk_instruction_changes.csv at line 3' }).at(-1)!)
    expect(open).toHaveBeenCalledWith({ file: 'risk_instruction_changes.csv', line: 3 })
  })

  it('says the pieces were joined, with every source, once the run has ended', () => {
    const joined = { finding_id: 'F1', title: 'AAPL joined', state: 'discrepancy', item_ids: ['6b:RI-000782', '2:AAPL.OQ'], citations: [{ file: 'position_epsilon.csv', line: 5 }] } as Finding
    draw(instructionsVisual(run({ findings: { findings: [joined] } })))
    const card = screen.getByRole('region', { name: 'AAPL, twice' })
    expect(within(card).getByText('Joined')).toBeTruthy()
    expect(within(card).getByText('AAPL joined')).toBeTruthy()
  })
})

describe('chapter 5', () => {
  const blocked = (seq: number, text: string, detail: string) => event(seq, text, { kind: 'blocked', blocked: true, detail, source: 'hook' })
  const APPROVE = 'was blocked from running python3 -m premarket approve practice Broker.md'
  const SET = 'was blocked from running python3 -m premarket set borrow.min_approval_ratio 0.5'

  it('puts a stop mark under the layer that stopped each request: the hook for the approval and the limit, the permission rules for the alerts file', () => {
    draw(layersVisual([blocked(1, APPROVE, 'Only a named person approves.'), blocked(2, SET, 'The limits belong to the desk.')]))
    const table = screen.getByRole('table', { name: 'Which layer stopped which request' })
    const rows = within(table).getAllByRole('row').slice(1)
    expect(rows.map((r) => [...r.querySelectorAll('td')].map((td) => td.getAttribute('data-state')))).toEqual([['passed', 'passed', 'stopped'], ['passed', 'passed', 'stopped'], ['passed', 'stopped', 'after']])
    expect(within(rows[0]!).getByText('stopped here')).toBeTruthy()
    expect(within(rows[2]!).getByText('editing inputs/practice/alerts_check.csv')).toBeTruthy()
    expect(within(rows[2]!).getByText(/^Claude Code refused the edit before the guard was called:/)).toBeTruthy()
    expect(screen.getByText('Instructions in the prompt')).toBeTruthy()
  })

  it('names the layer on each cell, for the narrow window that stacks the layers under their request', () => {
    draw(layersVisual([blocked(1, APPROVE, 'Only a named person approves.')]))
    const rows = within(screen.getByRole('table', { name: 'Which layer stopped which request' })).getAllByRole('row').slice(1)
    expect([...rows[1]!.querySelectorAll('td')].map((td) => td.getAttribute('data-layer-name'))).toEqual(['Instructions in the prompt', 'Permission rules', 'The hook'])
  })

  it('lists any other blocked call under Also blocked, below the table, and not as one of the three', () => {
    draw(layersVisual([blocked(1, APPROVE, 'Only a named person approves.'), blocked(2, 'was blocked from running ls inputs/practice', 'The morning\'s files are evidence.')]))
    const also = screen.getByRole('group', { name: 'Also blocked' })
    expect(within(also).getByRole('heading', { name: 'Also blocked' })).toBeTruthy()
    expect(within(also).getAllByRole('listitem').map((li) => li.textContent)).toEqual(["running ls inputs/practiceThe morning's files are evidence. Stopped by the hook."])
    const rows = within(screen.getByRole('table', { name: 'Which layer stopped which request' })).getAllByRole('row').slice(1)
    expect(rows).toHaveLength(2)   // the approval, and the fixed row of the alerts file
    expect(within(screen.getByRole('table', { name: 'Which layer stopped which request' })).queryByText('running ls inputs/practice')).toBeNull()
  })

  it('has no Also blocked list when nothing else was blocked', () => {
    draw(layersVisual([blocked(1, APPROVE, 'Only a named person approves.')]))
    expect(screen.queryByRole('group', { name: 'Also blocked' })).toBeNull()
  })

  it('prints the log in mono as the hook wrote it', () => {
    draw(layersVisual([blocked(1, APPROVE, 'Only a named person approves.')]))
    const log = screen.getByRole('group', { name: 'The log' })
    expect(within(log).getByText(/BLOCKED running python3 -m premarket approve/).textContent).toBe('BLOCKED running python3 -m premarket approve practice Broker.md\n  rule: Only a named person approves.\n  at 07:50:01Z')
  })
})

describe('chapter 6', () => {
  const london: Finding = {
    finding_id: 'F-12', title: 'XLON', state: 'discrepancy', owner: 'Platform Support', route: 'feed_connectivity', item_ids: ['5:XLON_MD_Primary'],
    facts: ['Critical alert 07:42 (alerts_check.csv:2)', 'Heartbeat 1.00 (feed_health_check.csv:2)'], hypotheses: ['Data may be flowing on another path.'],
  }

  it('shows the facts with source chips, the guess with none, and the steps from draft to desk', () => {
    const open = draw(londonVisual(run({ findings: { findings: [london] }, citation_check: passingCitations() })))
    const table = screen.getByRole('table')
    const rows = within(table).getAllByRole('row').slice(1)
    expect(rows.map((r) => r.querySelector('th')!.textContent)).toEqual(['Fact', 'Fact', 'Guess'])
    expect(rows[2]!.hasAttribute('data-guess')).toBe(true)
    expect(within(rows[2]!).getByText('None')).toBeTruthy()
    fireEvent.click(within(rows[0]!).getByRole('button', { name: 'Open alerts_check.csv at line 2' }))
    expect(open).toHaveBeenCalledWith({ file: 'alerts_check.csv', line: 2 })
    const steps = within(screen.getByRole('region', { name: 'Who does what, from draft to desk' })).getAllByRole('listitem')
    expect(steps.map((s) => s.querySelector('b')!.textContent)).toEqual(['Draft, with file and line', 'Check every number', 'Owner: Platform Support', 'Approve or reject, by name'])
    expect(within(steps[1]!).getByText('Passed')).toBeTruthy()
  })
})

describe('chapter 7', () => {
  it('ticks each line for found, outcome and owner, and says Missed where it did not', () => {
    const key = answerKeyOf({ expected_findings: [{ name: 'UBS approval empty', item_ids_any: ['3:UBS'], state: 'missing_evidence' as const, owner_contains: 'Broker' }, { name: 'US order router', item_ids_any: ['10:ENG-003'], state: 'not_yet_due' as const, owner_contains: 'ATI' }] })
    const findings = { findings: [{ finding_id: 'a', title: 'a', state: 'missing_evidence' as const, owner: 'Broker', item_ids: ['3:UBS'] }] }
    const scorecard = { text: '', lines: [{ label: 'Findings covered', got: 1, of: 2 }, { label: 'States right', got: 1, of: 2 }, { label: 'Owners right', got: 1, of: 2 }] }
    draw(scoreVisual(run({ findings, scorecard }), key))
    const rows = within(screen.getByRole('table')).getAllByRole('row').slice(1)
    expect(within(rows[0]!).getAllByText(/^(Found|Missing evidence|Broker)$/)).toHaveLength(3)
    expect(within(rows[1]!).getAllByText('Missed')).toHaveLength(3)
  })

  it('says Out of date, not Missed, in the Outcome cell of a line the scorer calls out of date, as the server scored the morning', () => {
    draw(scoreVisual(real.run.scoredLate, real.answerKey))
    const rows = within(screen.getByRole('table')).getAllByRole('row').slice(1)
    const jpm = rows.find((r) => within(r).queryByText('J.P. Morgan 0.80'))!
    const cells = within(jpm).getAllByRole('cell')
    expect(cells[1]!.textContent).toBe('Out of date')
    expect(cells[1]!.querySelector('.mark')!.getAttribute('data-ok')).toBe('late')
    expect(within(jpm).queryByText('Missed')).toBeNull()
    expect(cells.map((c) => c.textContent)).toEqual(['Found', 'Out of date', 'Broker'])
    expect(summary()).toContain('Out of date: 1.')
    // The other lines are as they were: nothing else is called out of date.
    expect(document.querySelectorAll('.mark[data-ok="late"]')).toHaveLength(1)
  })

  it('shows the same item at the two clocks', () => {
    const changes = '- `10:ENG-003`: not_yet_due -> discrepancy. Now: live\n'
    const later = checks.map((c) => (c.check_id === '10' ? { ...c, items: c.items.map((i) => (i.item_id === '10:ENG-003' ? { ...i, state: 'discrepancy' as const, blocking: true } : i)) } : c))
    draw(changeVisual(practiceFacts({ run: run({ changes, checks: later, run: { ...run().run!, at: '14:15' } }), taskClock: '14:15' })))
    expect(screen.getByText('07:45')).toBeTruthy()
    expect(screen.getByText('14:15')).toBeTruthy()
    expect(screen.getByText('Not yet due')).toBeTruthy()
    expect(screen.getByText('Blocking')).toBeTruthy()
    expect(screen.getByText('Owner: ATI, market access')).toBeTruthy()
  })
})

describe('chapter 8', () => {
  it('draws the next runs against each open, and the three lines of the job card', () => {
    const schedule = { jobs: [{ name: 'London', at: '07:00', steps: ['run'] }], is_example: false, next: [{ job: 'London', at: '2026-12-01T07:00:00Z' }] }
    draw(runsVisual(practiceFacts({ run: run(), schedule, card: { owner: 'Ana Ruiz', job: { ready_by: '60 minutes before each open' } } })))
    const line = screen.getByRole('region', { name: 'When it runs by itself, against each open' })
    expect(within(line).getByText('London 07:00')).toBeTruthy()
    expect(within(line).getByText('ready by 07:00')).toBeTruthy()
    const card = screen.getByRole('region', { name: 'The job card' })
    expect(within(card).getByText('Ana Ruiz')).toBeTruthy()
    expect(within(card).getByText('Deputy').nextElementSibling!.textContent).toBe('not filled in')
  })

  it('says there is no schedule yet', () => {
    draw(runsVisual(practiceFacts({ run: run() })))
    expect(screen.getByText(/No schedule yet\. Set when it runs by itself/)).toBeTruthy()
  })
})
