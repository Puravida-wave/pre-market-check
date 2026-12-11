import { cleanup, render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import type { RunState } from '../../../shared/api/types'
import { deskStore } from '../../state/desk'
import { real } from '../../test/real'
import { decisionOf } from '../../test/runState'
import { EarlierRuns } from '../../../shared/components/EarlierRuns'
import { flaggedWithChecks } from './items'
import { ItemList } from './ItemList'
import { StepDetails } from './StepDetails'
import { buildTimeline } from './timelineModel'

afterEach(() => cleanup())

const workflow = real.meta.workflow
const row = (run: RunState, key: string) => buildTimeline(run, workflow).flatMap((g) => g.rows).find((r) => r.key === key)!
const show = (run: RunState, key: string) => render(<StepDetails row={row(run, key)} run={run} day="practice" onOpenFile={() => undefined} onReview={() => undefined} />)

describe('what a step checked about itself', () => {
  it('says what it checked and what it found, in the words the server sends with the step', () => {
    show(real.run.saved, 'cite')
    expect(screen.getByText('Checked:')).toBeTruthy()
    const validation = real.run.saved.steps.find((s) => s.key === 'cite')!.validation!
    expect(screen.getByText(validation.detail)).toBeTruthy()
    expect(document.querySelector('.step-check')!.getAttribute('data-ok')).toBe('true')
  })

  it('says a check that did not hold is not in order, with what it found', () => {
    const run: RunState = { ...real.run.saved, steps: real.run.saved.steps.map((s) => (s.key === 'checks' ? { ...s, validation: { check: 'Each check shows the rows it read', ok: false, detail: '3 items cite no row.' } } : s)) }
    show(run, 'checks')
    expect(screen.getByText('Not in order:')).toBeTruthy()
    expect(screen.getByText('3 items cite no row.')).toBeTruthy()
  })

  it('says nothing of a step that has nothing to read yet', () => {
    show(real.run.checks, 'approval')
    expect(document.querySelector('.step-check')).toBeNull()
  })

  it('says which rules the states came from and which settings the run was made under', () => {
    show(real.run.checks, 'classify')
    expect(screen.getByText(`Rules version ${real.run.checks.run!.rules_version}. Made under the settings ${real.run.checks.run!.settings_fingerprint}: a limit that changes gives another set.`)).toBeTruthy()
  })

  it('says who decided a draft, and when, in the time of the story and never the clock of the machine', () => {
    deskStore.set({ desk: real.desk.saved, me: null })
    show(real.run.judged, 'approval')
    const line = screen.getAllByRole('listitem').find((li) => li.textContent?.startsWith('Broker.md'))!
    expect(line.textContent).toBe('Broker.md: approved by Ana Ruiz, AOMC analyst, 07:54. Checked against the file')
    expect(document.body.textContent).not.toMatch(/\d{4}-\d{2}-\d{2}|\d{2}:\d{2}:\d{2}Z/)
  })
})

describe('the judges, the hold or trade decision and the remembering, in the system view', () => {
  it('says what the judges are for, what they checked and how to run them, with the day filled in', () => {
    show(real.run.judged, 'judge')
    expect(screen.getByText(row(real.run.judged, 'judge').def!.plain)).toBeTruthy()
    const validation = real.run.judged.steps.find((s) => s.key === 'judge')!.validation!
    expect(screen.getByText(validation.detail)).toBeTruthy()
    expect(document.querySelector('.step-check')!.getAttribute('data-ok')).toBe('true')
    expect(document.body.textContent).toContain('Run it with python3 -m premarket judge practice. It writes runs/practice/judge.json.')
  })

  it('says what the hold or trade decision is for and what it checked, and where it is kept', () => {
    show(real.run.judged, 'hold_or_trade')
    expect(screen.getByText(row(real.run.judged, 'hold_or_trade').def!.plain)).toBeTruthy()
    expect(screen.getByText(real.run.judged.steps.find((s) => s.key === 'hold_or_trade')!.validation!.detail)).toBeTruthy()
    expect(document.body.textContent).toContain('It writes runs/practice/board_decisions.json.')
  })

  it('says what remembering is for, and says nothing of a check it has not made', () => {
    show(real.run.judged, 'remember')
    expect(screen.getByText(row(real.run.judged, 'remember').def!.plain)).toBeTruthy()
    expect(document.querySelector('.step-check')).toBeNull()
    expect(document.body.textContent).toContain('It writes feedback/practice/ and memory/practice.json.')
  })
})

describe('who decided, in the system view', () => {
  it('says the role the person had saved, in the desk\'s own label, beside the time of the story', () => {
    deskStore.set({ desk: real.desk.saved, me: null })
    const [first] = real.run.judged.drafts
    const run: RunState = { ...real.run.judged, drafts: [{ ...first!, decision: decisionOf() }] }
    show(run, 'approval')
    expect(screen.getAllByRole('listitem')[0]!.textContent).toBe(`${first!.name}: approved by Ana Ruiz, AOMC analyst, 07:54`)
    deskStore.set({ desk: null, me: null })
  })
})

describe('the number check in the system view', () => {
  it('says out of date as its own result: the step names the setting that moved, and the body lists the two findings it touches, with what the engine said', () => {
    const run = real.run.outOfDate
    expect(row(run, 'cite').result).toBe('The findings are out of date: they were written under other settings (the borrow limit was not set and is now 0.85), so 2 items no longer match the checks. Run the agent again.')
    show(run, 'cite')
    const list = screen.getByRole('list', { name: 'The findings that are out of date' })
    expect(within(list).getAllByRole('listitem').map((li) => li.textContent)).toEqual([
      'F-10 (3:J.P. Morgan): the engine said 3:J.P. Morgan was missing evidence when the findings were written and says discrepancy now',
      'F-10G (3:Goldman Sachs): the engine said 3:Goldman Sachs was missing evidence when the findings were written and says completed now',
    ])
    // The sentence is said once, in the step's line, and the numbers are said to hold, not to be wrong.
    expect(screen.queryByText(/The findings were written under other settings/)).toBeNull()
    expect(screen.getByText('Checked:')).toBeTruthy()
    expect(screen.getByText(/out of date, not wrong/)).toBeTruthy()
    expect(screen.queryByText('Not in order:')).toBeNull()
  })

  it('shows a finding that does not fit its format as a technical failure, and a draft that does not as a note', () => {
    const run: RunState = {
      ...real.run.saved,
      citation_check: {
        ...real.run.saved.citation_check!, ok: false, status: 'fail',
        technical_failures: [{ finding_id: 'F-3', skill: 'alerts-triage', problems: ['finding.facts needs at least 1 item.'] }],
        draft_format: [{ draft: 'ATI.md', problems: ['draft.found[3].sources has 0 items.'] }],
      },
    }
    show(run, 'cite')
    expect(screen.getByRole('list', { name: 'Findings that do not fit their format' }).textContent).toBe('F-3 does not fit the format of its skill (alerts triage), so it is a technical failure: finding.facts needs at least 1 item.')
    expect(screen.getByText('One draft does not follow the draft format (ATI). A person reads each draft before it is approved.')).toBeTruthy()
  })

  it('says a passing check beside a draft that does not follow the format, as a note and never as a failure', () => {
    show(real.run.saved, 'cite')
    expect(screen.getByText(/do not follow the draft format/)).toBeTruthy()
    expect(document.querySelector('.step-check')!.getAttribute('data-ok')).toBe('true')
  })
})

describe('the items the checks flagged', () => {
  it('marks an open incident', () => {
    render(<ItemList items={flaggedWithChecks(real.run.at1415)} onOpenFile={() => undefined} />)
    const eng = screen.getAllByRole('listitem').find((li) => li.querySelector('.item-name')?.textContent === 'ENG-003')!
    expect(within(eng).getByText('Open incident')).toBeTruthy()
  })

  it('says the engine\'s own note about a line with no limit to be judged by, as missing evidence', () => {
    render(<ItemList items={flaggedWithChecks(real.run.checks)} onOpenFile={() => undefined} />)
    const gs = screen.getAllByRole('listitem').find((li) => li.textContent?.includes('Goldman Sachs'))!
    expect(within(gs).getByText('No limit set, no verdict.')).toBeTruthy()
    expect(within(gs).getByText('missing evidence')).toBeTruthy()
  })

  it('shows the rule and the IDs an item was joined on in the code\'s own words', () => {
    render(<ItemList items={flaggedWithChecks(real.run.at1415)} onOpenFile={() => undefined} />)
    const eng = screen.getAllByRole('listitem').find((li) => li.textContent?.includes('10:ENG-003') || li.textContent?.includes('ENG-003'))!
    expect(eng.querySelector('.item-raw-body')!.textContent).toMatch(/rule: discrepancy/)
    expect(eng.querySelector('.item-raw-body')!.textContent).toMatch(/joined on: .*engine ENG-003/)
  })
})

describe('the earlier runs of a day', () => {
  it('number the runs and say the time of day each judged the markets at, not the clock of the machine', () => {
    render(<EarlierRuns history={real.run.at1415.history} />)
    const n = real.run.at1415.history.length
    expect(screen.getAllByRole('listitem').map((li) => li.textContent)).toEqual(Array.from({ length: n }, (_, i) => `Run ${n - i}, judged at 07:45`))
    expect(document.body.textContent).not.toMatch(/2026|practice-/)
  })
})
