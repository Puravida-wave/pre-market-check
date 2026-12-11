import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Check, CheckItem } from '../../../shared/api/types'
import { makeRun, workflow } from '../../test/runState'
import { flaggedWithChecks } from './items'
import { ItemList } from './ItemList'
import { StepDetails } from './StepDetails'
import { buildTimeline } from './timelineModel'

afterEach(() => cleanup())

const item = (patch: Partial<CheckItem> & Pick<CheckItem, 'item_id' | 'state' | 'observed'>): CheckItem => ({ evidence: [], rule: null, incident: false, ids: {}, ...patch })
const check = (id: string, name: string, items: CheckItem[]): Check => ({ check_id: id, name, stream: 'x', state: 'completed', summary: '', items })

const UBS = item({ item_id: '3:UBS', state: 'missing_evidence', observed: 'requested 42000000, approved is empty (no response)', scope: { type: 'broker', value: 'UBS' }, evidence: [{ file: 'borrow_check.csv', line: 5, fields: {} }] })
const QTG = item({
  item_id: '1:7203.T', state: 'known_explanation', observed: 'qtg 2895.5, bbg 2895.5 (0.0 bps), reu 2895.0 (1.7 bps), date 2026-11-02 (expected 2026-11-02)',
  scope: { type: 'security', value: '7203.T', region: 'APAC' },
  evidence: [{ file: 'close_price_check.csv', line: 7, fields: {} }, { file: 'trading_hours.csv', line: 7, fields: {} }],
})
const run = makeRun(undefined, { checks: [check('1', 'Close prices', [QTG]), check('3', 'Borrow', [UBS])] })

describe('the classifier trace on the state', () => {
  it('shows the rule that fired and its inputs on hover and on focus, only for an item that carries one', () => {
    const traced = item({ ...UBS, rule: { name: 'missing_evidence', inputs: { cell: 'ApprovedBorrowDollars', value: 'blank' } } })
    render(<ItemList items={flaggedWithChecks(makeRun(undefined, { checks: [check('3', 'Borrow', [traced, QTG])] }))} onOpenFile={() => undefined} />)
    const rows = screen.getAllByRole('listitem')
    const trace = within(rows[0]!).getByRole('button', { name: /missing evidence/ })
    expect(screen.queryByRole('tooltip')).toBeNull()
    fireEvent.focus(trace)
    expect(screen.getByRole('tooltip').textContent).toContain('missing evidence. It was given: cell ApprovedBorrowDollars, value blank.')
    expect(within(rows[1]!).queryByRole('button', { name: /known explanation/ })).toBeNull()
  })
})

describe('what the checks flagged, in desk words', () => {
  it('leads with the thing and the check it came from, then the state as the engine says it, then one sentence', () => {
    render(<ItemList items={flaggedWithChecks(run)} onOpenFile={() => undefined} />)
    const first = screen.getAllByRole('listitem')[0]!
    expect(first.querySelector('.item-name')!.textContent).toBe('UBS')
    expect(first.querySelector('.item-check')!.textContent).toBe('Borrow')
    expect(first.querySelector('.state')!.getAttribute('data-s')).toBe('missing_evidence')
    expect(first.querySelector('.state-label')!.textContent).toBe('missing evidence')
    expect(first.querySelector('.item-says')!.textContent).toBe('Asked 42,000,000. No approved amount yet: UBS has not answered.')
    // the engine's own line is not on the screen until it is asked for
    const shown = first.cloneNode(true) as HTMLElement
    shown.querySelector('details')!.remove()
    expect(shown.textContent).not.toContain('3:UBS')
    expect(shown.textContent).not.toContain('requested 42000000')
  })

  it('puts the missing answer before the known explanation', () => {
    render(<ItemList items={flaggedWithChecks(run)} onOpenFile={() => undefined} />)
    expect(screen.getAllByRole('listitem').map((li) => li.querySelector('.item-name')!.textContent)).toEqual(['UBS', '7203.T'])
  })

  it('shows each source as a chip of its own, "borrow_check.csv, line 5", never run together', () => {
    render(<ItemList items={flaggedWithChecks(run)} onOpenFile={() => undefined} />)
    const qtg = screen.getAllByRole('listitem')[1]!
    const chips = [...qtg.querySelectorAll('.src-chip')]
    expect(chips.map((c) => c.textContent)).toEqual(['close_price_check.csv, line 7', 'trading_hours.csv, line 7'])
    expect(chips.every((c) => c.tagName === 'BUTTON')).toBe(true)
    expect(qtg.querySelector('.item-src-l')!.textContent).toBe('Source:')
    // two buttons, side by side as separate things (the page spaces them), and no "file:line" glued text anywhere on show
    expect(qtg.querySelector('.item-src')!.querySelectorAll('button')).toHaveLength(2)
    const shown = qtg.cloneNode(true) as HTMLElement
    shown.querySelector('details')!.remove()
    expect(shown.textContent).not.toMatch(/\.csv:\d/)
  })

  it('opens the Files tab at the line when a source is pressed', () => {
    const open = vi.fn()
    render(<ItemList items={flaggedWithChecks(run)} onOpenFile={open} />)
    fireEvent.click(screen.getByRole('button', { name: 'Open borrow_check.csv at line 5' }))
    expect(open).toHaveBeenCalledWith({ file: 'borrow_check.csv', line: 5 })
  })

  it('keeps the engine\'s raw line one click away, "Show the code\'s own words"', () => {
    render(<ItemList items={flaggedWithChecks(run)} onOpenFile={() => undefined} />)
    const first = screen.getAllByRole('listitem')[0]!
    const fold = first.querySelector('details.item-raw') as HTMLDetailsElement
    expect(fold.open).toBe(false)
    expect(within(fold).getByText("Show the code's own words")).toBeTruthy()
    expect(fold.querySelector('pre')!.textContent).toBe('missing_evidence 3:UBS\nrequested 42000000, approved is empty (no response)\nborrow_check.csv:5')
  })

  it('keeps what a check of another shape said, and does not say what qtg, bbg or reu are', () => {
    render(<ItemList items={flaggedWithChecks(run)} onOpenFile={() => undefined} />)
    const qtg = screen.getAllByRole('listitem')[1]!
    expect(qtg.querySelector('.item-says')!.textContent).toBe('qtg 2895.5, bbg 2895.5 (0.0 bps), reu 2895.0 (1.7 bps), date 2026-11-02 (expected 2026-11-02)')
    expect(qtg.querySelector('.item-check')!.textContent).toBe('Close prices, APAC')
  })
})

describe('the step "Run the checks" in the system view', () => {
  const row = (r = run) => buildTimeline(r, workflow).flatMap((g) => g.rows).find((x) => x.key === 'checks')!

  it('says what the checks are in desk words: small programs, one settings file, no AI', () => {
    render(<StepDetails row={row()} run={run} day="practice" onOpenFile={() => undefined} onReview={() => undefined} />)
    expect(screen.getByText('2 small programs check the morning, one per check. Every limit they use sits in one settings file the desk owns. None of them asks the AI anything, so the same data always gives the same answer.')).toBeTruthy()
    expect(document.body.textContent).not.toContain('plain code')
    expect(document.body.textContent).not.toContain('threshold')
  })

  it('lists the flagged items under it with their sources', () => {
    render(<StepDetails row={row()} run={run} day="practice" onOpenFile={() => undefined} onReview={() => undefined} />)
    expect(screen.getByRole('list', { name: 'What the checks flagged' })).toBeTruthy()
    expect(screen.getAllByRole('button', { name: /^Open .* at line/ })).toHaveLength(3)
  })

  it('keeps the other steps in the words of workflow.json', () => {
    const load = buildTimeline(run, workflow).flatMap((g) => g.rows).find((x) => x.key === 'load')!
    render(<StepDetails row={load} run={run} day="practice" onOpenFile={() => undefined} onReview={() => undefined} />)
    expect(screen.getByText(load.def!.plain)).toBeTruthy()
  })
})
