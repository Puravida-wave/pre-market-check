import { fireEvent, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cellsOf, part, screenWords } from '../../test/parts'
import { answer } from '../../test/screen'
import { LATE_MS, tick } from '../../test/time'
import { aFeedback, ATI_DECISION, BROKER_DECISION } from './test/answers'
import { decisions } from './test/decisionsPage'

const SENTENCE = 'On file for this day: 2 decisions on drafts, 1 confirmation, 1 hold or trade and 3 notes.'

describe('Record: the audit trail, every kind of record in full', () => {
  it('is the screen of the Record tab, and starts with one sentence that counts what is on file as the rows of the server\'s lists', async () => {
    decisions()
    expect(await screen.findByRole('heading', { level: 1, name: 'Record' })).toBeTruthy()
    await screen.findByText(SENTENCE)
    expect(answer()).toBe(SENTENCE)
    expect(screen.getByRole('link', { name: 'Record' }).getAttribute('aria-current')).toBe('page')
  })

  it('reads the feedback of the day the address names, once', async () => {
    const page = decisions(aFeedback(), { search: '?day=best_case' })
    await screen.findByText(SENTENCE)
    expect(page.server.asked().filter((asked) => asked.includes('/api/feedback'))).toEqual(['GET /api/feedback?day=best_case'])
  })

  it('shows every decision on a draft with the decision, who in the role they had, when, their exact words, and whether it still covers the text', async () => {
    decisions()
    await screen.findByText(SENTENCE)
    const drafts = part('Decisions on drafts')
    expect(cellsOf(drafts.getByRole('row', { name: /^ATI\.md/ }))).toEqual([
      'Approved', 'Ana Ruiz, AOMC analyst', "2026-12-01 21:40:11Z (07:54 on the story's clock)", 'Checked against the file.', 'Yes',
    ])
    expect(cellsOf(drafts.getByRole('row', { name: /^Broker\.md/ }))).toContain('No: the text changed after it')
  })

  it('says what a decision is out of date with, in the server\'s lists, when it still covers the text', async () => {
    const stale = { ...ATI_DECISION, out_of_date: { settings: ['borrow.min_approval_ratio'], items: ['3:UBS'] } }
    decisions(aFeedback({ drafts: [stale, BROKER_DECISION] }))
    await screen.findByText(SENTENCE)
    const row = part('Decisions on drafts').getByRole('row', { name: /^ATI\.md/ })
    expect(cellsOf(row)).toContain('Yes, out of date with setting borrow.min_approval_ratio, item 3:UBS')
  })

  it('shows an answer to an explanation by the record\'s own word, and a time with no story time as the real time alone', async () => {
    decisions()
    await screen.findByText(SENTENCE)
    const row = part('Answers to explanations').getByRole('row', { name: /^10:ENG-001/ })
    expect(row.textContent).toContain('Confirmed')
    expect(row.textContent).toContain('2026-12-01 21:41:00Z')
    expect(row.textContent).not.toContain('2026-12-01 21:41:00Z (')
    expect(row.textContent).toContain('No reason was written.')
    expect(row.textContent).toContain('Discrepancy')
  })

  it('says every hold or trade and every note, and a note by a person with no saved role as having none', async () => {
    decisions()
    await screen.findByText(SENTENCE)
    expect(part('Holds and trades').getByRole('row', { name: /^XLON/ }).textContent).toContain('Tom Baker, Execution trader')
    expect(part('Feedback').getAllByRole('row')).toHaveLength(4)
    expect(part('Feedback').getByRole('row', { name: /Still waiting\./ }).textContent).toContain('Ben Okoye, role not recorded')
    expect(part('Feedback').getByRole('row', { name: /Chase UBS/ }).textContent).toContain('Item 3:UBS')
  })

  it('says it is the desk\'s own record that a hold or trade is, and that nothing was sent', async () => {
    decisions()
    await screen.findByText(SENTENCE)
    expect(part('Holds and trades').getByText("Nothing was sent. This is the desk's own record.")).toBeTruthy()
  })
})

describe('Record: what the decisions became, and memory', () => {
  it('says in one line what the decisions became, as the server counts them, and lists no file of the folder', async () => {
    decisions()
    await screen.findByText(SENTENCE)
    expect(screenWords()).toContain('What the decisions became: 3 labelled cases, and 1 change to a skill waits for a person. Nothing here changes the model.')
    expect(screen.queryByText('README.md')).toBeNull()
  })

  it('says several changes wait, in the plural', async () => {
    const proposals = [{ path: 'a.md', modified_at: '2026-12-01T22:10:00Z' }, { path: 'b.md', modified_at: '2026-12-01T22:11:00Z' }]
    decisions(aFeedback({ learning: { cases: 1, proposals } }))
    await screen.findByText(SENTENCE)
    expect(screenWords()).toContain('1 labelled case, and 2 changes to a skill wait for a person.')
  })

  it('shows an open issue with who approved it, and the file and line it came from as a button that opens the row as it arrived', async () => {
    const file = { path: 'memory/practice.json', kind: 'text', lines: ['{', '  "issues": [', '    {', '      "id": "M-1"'] }
    const page = decisions(aFeedback(), { answers: { 'GET /api/days/practice/file': { json: file } } })
    await screen.findByText(SENTENCE)
    const memory = part('Memory')
    expect(memory.getByRole('row', { name: /^UBS has not answered; recheck before 08:00\./ }).textContent).toContain('Ana Ruiz')
    fireEvent.click(memory.getByRole('button', { name: 'Open memory/practice.json at line 4' }))
    expect(await screen.findByRole('heading', { name: 'memory/practice.json, line 4' })).toBeTruthy()
    expect(page.server.asked()).toContain('GET /api/days/practice/file?path=memory%2Fpractice.json')
  })

  it('says an example issue is one that ships with the repo', async () => {
    decisions(aFeedback({ memory: { example: true, issues: [] } }))
    expect(await screen.findByText('These issues are an example that ships with the repo.')).toBeTruthy()
  })

  it('says memory is empty, in words, when no open issue was approved for the day', async () => {
    decisions(aFeedback({ memory: null }))
    expect(await screen.findByText('No open issue was approved for this day.')).toBeTruthy()
  })
})

describe('Record: a part the server could not read is never an empty list', () => {
  it('shows the other parts and the server\'s sentence where the unread part would have been, and counts it as not read, not as 0', async () => {
    decisions(aFeedback({ drafts: null, problems: [{ part: 'drafts', sentence: 'feedback/drafts.json is not valid JSON.' }] }))
    expect(await screen.findByText('On file for this day: decisions not read, 1 confirmation, 1 hold or trade and 3 notes.')).toBeTruthy()
    expect(part('Decisions on drafts').getByText('feedback/drafts.json is not valid JSON.')).toBeTruthy()
    expect(part('Decisions on drafts').queryByRole('table')).toBeNull()
    expect(part('Feedback').getByRole('table')).toBeTruthy()
    expect(screenWords()).not.toMatch(/\b0 decisions/)
  })

  it('says memory could not be read, in the server\'s sentence, and not that no issue was approved', async () => {
    decisions(aFeedback({ memory: null, problems: [{ part: 'memory', sentence: 'memory/practice.json is not valid JSON.' }] }))
    expect(await screen.findByText('memory/practice.json is not valid JSON.')).toBeTruthy()
    expect(screen.queryByText('No open issue was approved for this day.')).toBeNull()
  })

  it('shows a problem about a part it has no place for at the top, with the part named', async () => {
    decisions(aFeedback({ problems: [{ part: 'learning', sentence: 'feedback/proposals could not be listed.' }] }))
    expect(await screen.findByText('learning: feedback/proposals could not be listed.')).toBeTruthy()
  })
})

describe('Record: a reading that failed', () => {
  it('says the feedback did not load, in the server\'s own sentence, and reads again on request', async () => {
    let refuse = true
    const refusal = { status: 403, json: { error: { code: 'person_not_saved', message: 'The feedback folder could not be read.' } } }
    decisions(aFeedback(), { answers: { 'GET /api/feedback': () => (refuse ? refusal : { json: aFeedback() }) } })
    const alert = await screen.findByRole('alert')
    expect(alert.textContent).toContain('The desk\'s feedback did not load')
    expect(alert.textContent).toContain('The feedback folder could not be read.')
    expect(screen.getByRole('heading', { level: 1, name: 'Record' })).toBeTruthy()
    refuse = false
    fireEvent.click(screen.getByRole('button', { name: 'Try again' }))
    expect(await screen.findByText(SENTENCE)).toBeTruthy()
  })
})

describe('Record: the feedback while the server has not yet answered', () => {
  beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
  afterEach(() => vi.useRealTimers())

  it('says it is reading the desk\'s feedback while it reads', async () => {
    decisions(aFeedback(), { answers: { 'GET /api/feedback': { json: aFeedback(), delayMs: LATE_MS } } })
    expect(await screen.findByText('Reading The desk\'s feedback.')).toBeTruthy()
    expect(screen.queryByText(SENTENCE)).toBeNull()
    await tick(LATE_MS)
    await screen.findByText(SENTENCE)
  })
})
