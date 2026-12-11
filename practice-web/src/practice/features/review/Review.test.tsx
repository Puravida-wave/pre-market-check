import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../../../shared/api'
import { ApiError } from '../../../shared/api/errors'
import type { Confirmation, Draft, ExplainedItem, Judge } from '../../../shared/api/types'
import { deskStore } from '../../state/desk'
import { rememberName } from '../../state/name'
import { reloadRun } from '../../state/live'
import { real } from '../../test/real'
import { decisionOf, makeJudge, makeRun, marksOf } from '../../test/runState'
import { Drafts } from './Drafts'

vi.mock('../../../shared/api', () => ({ api: { decide: vi.fn(), confirmExplanation: vi.fn() } }))
vi.mock('../../state/live', () => ({ reloadRun: vi.fn(async () => undefined) }))

// jsdom has no modal dialogs. This is enough for the Dialog component: open it, close it.
beforeEach(() => {
  sessionStorage.clear()
  HTMLDialogElement.prototype.showModal = function showModal(this: HTMLDialogElement) { this.setAttribute('open', '') }
  HTMLDialogElement.prototype.close = function close(this: HTMLDialogElement) { this.removeAttribute('open') }
  vi.mocked(api.decide).mockResolvedValue({ ok: true })
  vi.mocked(api.confirmExplanation).mockResolvedValue({ ok: true })
})
afterEach(() => {
  cleanup()
  vi.clearAllMocks()
})

const REASONS = ['3:Barclays is a known explanation and nobody has confirmed it.', 'The quote check has not passed.']
const draftOf = (name: string, patch: Partial<Draft> = {}): Draft => ({ ...makeRun().drafts[0]!, name, owner: name.replace('.md', ''), ...patch })

const confirmation = (patch: Partial<Confirmation> = {}): Confirmation => ({ decision: 'confirmed', by: 'Ana Ruiz', role: 'aomc_analyst', at: '2026-11-23T07:41:00Z', story_at: '07:54', note: '', current: true, ...patch })
const explainedOf = (patch: Partial<ExplainedItem> = {}): ExplainedItem => ({
  item_id: '3:Barclays', engine_state: 'discrepancy', finding_id: 'F1', explanation: 'Barclays raised the limit by email on Monday.', digest: 'd1', confirmation: null,
  citations: [{ file: 'borrow_check.csv', line: 6, field: 'approved', value: '16.5M', quote: 'limit raised to 16.5M' }, { file: 'notes.txt', line: '3-4' }],
  ...patch,
})

const show = (drafts: Draft[], explained: ExplainedItem[] = [], judge: Judge | null = null) => render(<Drafts drafts={drafts} explained={explained} scenario="practice" judge={judge} />)
const type = (label: string, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } })

describe('the role of the person at the desk', () => {
  const as = (role: string) => deskStore.set({ desk: real.desk.saved, me: { name: 'Ben Okoye', role, codes: false, set_at: '', story_at: '' } })
  afterEach(() => deskStore.set({ desk: null, me: null }))

  it('turns Approve and Reject off, and says why, for a role that does not approve drafts', () => {
    as('execution_trader')
    show([draftOf('Broker.md')])
    expect(screen.getByRole('button', { name: 'Approve' }).getAttribute('aria-disabled')).toBe('true')
    expect(screen.getByRole('button', { name: 'Reject' }).getAttribute('aria-disabled')).toBe('true')
    expect(screen.getAllByText('Only AOMC analyst may approve or reject a draft, and Ben Okoye is saved as Execution trader.').length).toBeGreaterThan(0)
    fireEvent.click(screen.getByRole('button', { name: 'Approve' }))
    expect(screen.queryByRole('dialog', { name: /Approve the draft/, hidden: true })?.hasAttribute('open') ?? false).toBe(false)
  })

  it('leaves both buttons on for an AOMC analyst, and for a person who has not said who they are, where the server decides', () => {
    as('aomc_analyst')
    show([draftOf('Broker.md')])
    expect(screen.getByRole('button', { name: 'Approve' }).getAttribute('aria-disabled')).toBeNull()
    cleanup()
    deskStore.set({ desk: null, me: null })
    show([draftOf('Broker.md')])
    expect(screen.getByRole('button', { name: 'Reject' }).getAttribute('aria-disabled')).toBeNull()
  })
})

describe('a draft that cannot be approved yet', () => {
  it('says why under the buttons, turns Approve off and leaves Reject on', () => {
    show([draftOf('Financing.md', { blocked: REASONS })])
    const note = screen.getByText('Not ready to approve:').closest('.notice') as HTMLElement
    expect(within(note).getAllByRole('listitem').map((li) => li.textContent)).toEqual(REASONS)
    expect(screen.getByRole('button', { name: 'Approve' }).getAttribute('aria-disabled')).toBe('true')
    expect(screen.getByRole('button', { name: 'Reject' }).getAttribute('aria-disabled')).toBeNull()
  })

  it('does not open the approve dialog, but opens the reject one', () => {
    show([draftOf('Financing.md', { blocked: REASONS })])
    fireEvent.click(screen.getByRole('button', { name: 'Approve' }))
    expect(screen.queryByRole('dialog')).toBeNull()
    fireEvent.click(screen.getByRole('button', { name: 'Reject' }))
    expect(screen.getByRole('dialog', { name: 'Reject the draft to Financing' })).toBeTruthy()
  })

  it('shows no reasons and keeps Approve on when nothing blocks the draft', () => {
    show([draftOf('Ops.md')])
    expect(screen.queryByText('Not ready to approve:')).toBeNull()
    expect(screen.getByRole('button', { name: 'Approve' }).getAttribute('aria-disabled')).toBeNull()
  })

  it('shows what the server says when it still refuses the approval, and asks for the run again', async () => {
    const said = 'This draft cannot be approved yet. 3:Barclays is not confirmed. You can still reject it.'
    vi.mocked(api.decide).mockRejectedValue(new ApiError(409, 'approval_blocked', said))
    show([draftOf('Ops.md')])
    fireEvent.click(screen.getByRole('button', { name: 'Approve' }))
    type('Your name', 'Ana Ruiz')
    fireEvent.click(screen.getByRole('button', { name: 'Approve this text' }))
    expect((await screen.findByRole('alert')).textContent).toBe(said)
    expect(reloadRun).toHaveBeenCalledWith('practice')
    expect(screen.getByRole('dialog')).toBeTruthy()
  })

  it('says in the server\'s plain words that the draft changed after it was opened, sends the digest it was read at, and reads the run again so the new text shows', async () => {
    const { code, message: said } = real.errors.draftChanged
    expect(said).toBe('The draft changed after you opened it. Read it again before you decide. Nothing was recorded.')
    vi.mocked(api.decide).mockRejectedValue(new ApiError(409, code, said))
    show([draftOf('Ops.md', { sha256: 'abc' })])
    fireEvent.click(screen.getByRole('button', { name: 'Approve' }))
    type('Your name', 'Ana Ruiz')
    fireEvent.click(screen.getByRole('button', { name: 'Approve this text' }))
    expect((await screen.findByRole('alert')).textContent).toBe(said)
    expect(api.decide).toHaveBeenCalledWith('practice', expect.objectContaining({ draft: 'Ops.md', sha256: 'abc' }))
    expect(reloadRun).toHaveBeenCalledWith('practice')
  })
})

describe('while two findings are out of date, as the server sent the drafts', () => {
  const article = (owner: string) => within(screen.getByText(`To ${owner}`).closest('article') as HTMLElement)
  const NOTE = "2 other findings are out of date, because the borrow limit was not set and is now 0.85. Code found no tie to this draft (owner, names, figures, rows), so it can be decided. It did not judge the words: read it in full."
  const held = ['Broker', 'Execution desk']

  it('lets a draft that carries none of them be decided, with the server\'s note beside its Approve button', () => {
    show(real.run.savedLate.drafts)
    for (const owner of ['ATI', 'Forecasting support', 'Platform Support']) {
      const draft = article(owner)
      expect(draft.getByRole('button', { name: 'Approve' }).getAttribute('aria-disabled'), owner).toBeNull()
      expect(draft.getByText(NOTE), owner).toBeTruthy()
      expect(draft.queryByText('Not ready to approve:'), owner).toBeNull()
    }
  })

  it('holds the drafts that carry a finding that is out of date, the owner it was written for and the owner the checks give it to now: each lists the server\'s reason, turns Approve off, leaves Reject on, and shows no note', () => {
    show(real.run.savedLate.drafts)
    for (const owner of held) {
      const draft = article(owner)
      expect(draft.getByRole('button', { name: 'Approve' }).getAttribute('aria-disabled'), owner).toBe('true')
      expect(draft.getByRole('button', { name: 'Reject' }).getAttribute('aria-disabled'), owner).toBeNull()
      expect(draft.getByText('Not ready to approve:'), owner).toBeTruthy()
      expect(draft.getByText(real.run.savedLate.drafts.find((d) => d.owner === owner)!.blocked[0]!), owner).toBeTruthy()
      expect(draft.queryByText(NOTE), owner).toBeNull()
    }
    expect(screen.getAllByText(NOTE)).toHaveLength(3)
  })

  it('puts why a draft is held behind a small Why button, closed until it is pressed, and has none on a draft that can be decided', () => {
    show(real.run.savedLate.drafts)
    const broker = article('Broker')
    const why = broker.getByRole('button', { name: 'Why' })
    expect(why.getAttribute('aria-expanded')).toBe('false')
    const lines = real.run.savedLate.drafts.find((d) => d.owner === 'Broker')!.out_of_date_detail
    expect(lines).toHaveLength(2)
    for (const line of lines) expect(broker.queryByText(line)).toBeNull()
    fireEvent.click(why)
    expect(broker.getByRole('button', { name: 'Why' }).getAttribute('aria-expanded')).toBe('true')
    for (const line of lines) expect(broker.getByText(line)).toBeTruthy()
    expect(article('Execution desk').queryByText(lines[0]!)).toBeNull()   // each draft's own lines
    expect(article('Execution desk').getByRole('button', { name: 'Why' }).getAttribute('aria-expanded')).toBe('false')
    expect(article('ATI').queryByRole('button', { name: 'Why' })).toBeNull()
    fireEvent.click(broker.getByRole('button', { name: 'Why' }))
    for (const line of lines) expect(broker.queryByText(line)).toBeNull()
  })

  it('says on the record line of an approval that it was made while findings were out of date, in one sentence', () => {
    show(real.run.decidedLate.drafts)
    expect(article('ATI').getByText(/^Approved by .*Approved while 2 items were out of date: 3:J\.P\. Morgan and 3:Goldman Sachs \(the borrow limit was not set and is now 0\.85\)\.$/s)).toBeTruthy()
    expect(screen.getAllByText(/Approved while/)).toHaveLength(1)
    cleanup()
    const one = draftOf('Ops.md', { decision: decisionOf({ out_of_date: { settings: [], items: ['3:UBS'] } }) })
    show([one])
    expect(screen.getByText(/Approved while 1 item was out of date: 3:UBS\.$/)).toBeTruthy()
    cleanup()
    show([draftOf('Ops.md', { decision: decisionOf() }), draftOf('Fin.md', { decision: decisionOf({ decision: 'rejected', out_of_date: { settings: ['x'], items: ['3:UBS'] } }) })])
    expect(screen.queryByText(/Approved while/)).toBeNull()   // only an approval says it
  })

  it('sends the decision on a draft that carries none of them', async () => {
    show(real.run.savedLate.drafts)
    fireEvent.click(article('ATI').getByRole('button', { name: 'Approve' }))
    type('Your name', 'Ana Ruiz')
    fireEvent.click(screen.getByRole('button', { name: 'Approve this text' }))
    await waitFor(() => expect(api.decide).toHaveBeenCalledWith('practice', expect.objectContaining({ draft: 'ATI.md', by: 'Ana Ruiz', decision: 'approved' })))
  })

  it('shows no note when the check passed, or the draft is held', () => {
    show(real.run.judged.drafts)
    expect(screen.queryByText(/other findings are out of date/)).toBeNull()
  })
})

describe('the dialog where a person decides', () => {
  const MARKDOWN = '# Escalation draft: ATI\n\n**To:** ATI\n**Subject:** ENG-003 is down\n\n## What we found\n\n- The router is not running (`iota_services.csv:8`)\n- The alert is not acknowledged\n\n1. Restore the router\n2. Acknowledge the alert\n'
  const open = () => fireEvent.click(screen.getByRole('button', { name: 'Approve' }))
  const input = () => screen.getByLabelText('Your name') as HTMLInputElement

  it('starts with the name typed last in this session, like every other form, and lets the person change it', async () => {
    rememberName('Ana Ruiz')
    show([draftOf('Ops.md')])
    open()
    expect(input().value).toBe('Ana Ruiz')
    type('Your name', 'Tom Baker')
    fireEvent.click(screen.getByRole('button', { name: 'Approve this text' }))
    await waitFor(() => expect(api.decide).toHaveBeenCalledWith('practice', expect.objectContaining({ draft: 'Ops.md', by: 'Tom Baker', decision: 'approved' })))
  })

  it('starts empty when no name has been typed, so that no name is made up for anyone', () => {
    show([draftOf('Ops.md')])
    open()
    expect(input().value).toBe('')
  })

  it('shows the draft as a person reads it, with its headings, bold words and lists drawn, and the file as written one press away', () => {
    show([draftOf('ATI.md', { text: MARKDOWN, sha256: 'abc' })])
    open()
    const text = within(screen.getByRole('region', { name: 'The exact text of the draft to ATI' }))
    expect(text.getByRole('heading', { name: 'Escalation draft: ATI' })).toBeTruthy()
    expect(text.getByRole('heading', { name: 'What we found' })).toBeTruthy()
    expect(text.getByText('To:').tagName).toBe('STRONG')
    expect(text.getAllByRole('listitem').map((li) => li.textContent)).toEqual(['The router is not running (iota_services.csv:8)', 'The alert is not acknowledged', 'Restore the router', 'Acknowledge the alert'])
    expect(text.queryByText(/\*\*|##/)).toBeNull()
    fireEvent.click(screen.getByRole('button', { name: 'Show the file as written' }))
    expect(screen.getByRole('region', { name: 'The exact text of the draft to ATI' }).querySelector('pre')!.textContent).toBe(MARKDOWN)
    fireEvent.click(screen.getByRole('button', { name: 'Show it formatted' }))
    expect(screen.getByRole('region', { name: 'The exact text of the draft to ATI' }).querySelector('pre')).toBeNull()
  })

  it('sends the decision for the file\'s own fingerprint, whatever the reading view makes of the text', async () => {
    show([draftOf('ATI.md', { text: MARKDOWN, sha256: 'abc' })])
    open()
    type('Your name', 'Ana Ruiz')
    fireEvent.click(screen.getByRole('button', { name: 'Approve this text' }))
    await waitFor(() => expect(api.decide).toHaveBeenCalledWith('practice', expect.objectContaining({ draft: 'ATI.md', sha256: 'abc' })))
  })

  it('draws the draft the same way in the card, under Read the text, and says nothing a draft writes can run', () => {
    show([draftOf('ATI.md', { text: '## Heading\n\n<script>alert(1)</script> **bold**' })])
    fireEvent.click(screen.getByRole('button', { name: 'Read the text' }))
    const text = within(screen.getByRole('region', { name: 'Text of the draft to ATI' }))
    expect(text.getByRole('heading', { name: 'Heading' })).toBeTruthy()
    expect(text.getByText('bold').tagName).toBe('STRONG')
    expect(text.getByText(/<script>alert\(1\)<\/script>/)).toBeTruthy()   // shown as words
    expect(document.querySelector('script')).toBeNull()
  })
})

describe('the buttons of a draft that has a decision', () => {
  const decided = (decision: 'approved' | 'rejected', standing: 'current' | 'changed' = 'current') =>
    draftOf('Ops.md', { decision: decisionOf({ decision, note: decision === 'rejected' ? 'The amount is wrong.' : '', standing }) })
  const labels = () => screen.getAllByRole('button').map((b) => b.textContent).filter((t) => /^(Approve|Reject)/.test(t ?? ''))

  it('offers "Approve instead" and "Reject again" on a draft that was rejected', () => {
    show([decided('rejected')])
    expect(labels()).toEqual(['Approve instead', 'Reject again'])
  })

  it('keeps "Approve again" and "Reject instead" on a draft that was approved', () => {
    show([decided('approved')])
    expect(labels()).toEqual(['Approve again', 'Reject instead'])
  })

  it('goes back to "Approve" and "Reject" when the text changed after the decision, whichever it was', () => {
    show([decided('rejected', 'changed')])
    expect(labels()).toEqual(['Approve', 'Reject'])
    cleanup()
    show([decided('approved', 'changed')])
    expect(labels()).toEqual(['Approve', 'Reject'])
  })

  it('still opens the same dialogs from the new words', () => {
    show([decided('rejected')])
    fireEvent.click(screen.getByRole('button', { name: 'Approve instead' }))
    expect(screen.getByRole('dialog', { name: 'Approve the draft to Ops' })).toBeTruthy()
    cleanup()
    show([decided('rejected')])
    fireEvent.click(screen.getByRole('button', { name: 'Reject again' }))
    expect(screen.getByRole('dialog', { name: 'Reject the draft to Ops' })).toBeTruthy()
  })
})

describe('the problems the agent explained away', () => {
  it('is not there when there is nothing explained', () => {
    show([draftOf('Ops.md')])
    expect(screen.queryByRole('heading', { name: 'Problems the lead agent explained away' })).toBeNull()
  })

  it('shows the help line and, for each entry, what code said, the reason and its sources', () => {
    show([draftOf('Ops.md')], [explainedOf()])
    const section = screen.getByRole('heading', { name: 'Problems the lead agent explained away' }).closest('section') as HTMLElement
    expect(section.textContent).toContain('Code flagged these. The lead agent says there is a known reason. Check each reason and its sources, then confirm it or refuse it. No draft can be approved until each one is confirmed.')
    expect(section.querySelector('.state')!.getAttribute('data-s')).toBe('discrepancy')
    // the thing, not the id of the check item; the id is in the tooltip
    expect(section.textContent).toContain('Barclays')
    expect(section.querySelector('b[title="3:Barclays"]')!.textContent).toBe('Barclays')
    expect(section.textContent).toContain('Barclays raised the limit by email on Monday.')
    expect(within(section).getAllByRole('listitem').map((li) => li.textContent)).toEqual(['borrow_check.csv:6 approved: 16.5M "limit raised to 16.5M"', 'notes.txt:3-4'])
    expect(section.textContent).toContain('Waiting for a person')
    expect(screen.getByRole('button', { name: 'Confirm 3:Barclays' }).textContent).toBe('Confirm')
    expect(screen.getByRole('button', { name: 'Refuse 3:Barclays' }).textContent).toBe('Refuse')
  })

  it('puts a heading over the drafts so the two kinds of card are told apart', () => {
    show([draftOf('Ops.md')], [explainedOf()])
    expect(screen.getByRole('heading', { name: 'Drafts' })).toBeTruthy()
    cleanup()
    show([draftOf('Ops.md')])
    expect(screen.queryByRole('heading', { name: 'Drafts' })).toBeNull()
  })

  it('says so when the agent gave no sources', () => {
    show([], [explainedOf({ citations: [] })])
    expect(screen.getByText('The lead agent gave no sources.')).toBeTruthy()
    expect(screen.getByText('No drafts yet')).toBeTruthy()
  })

  it('shows a decision that still covers the explanation, with the role the person had saved', () => {
    deskStore.set({ desk: real.desk.saved, me: null })
    show([], [explainedOf({ confirmation: confirmation() }), explainedOf({ item_id: '3:UBS', confirmation: confirmation({ decision: 'refused', note: 'The email is from last week.' }) })])
    const cards = [...document.querySelectorAll('article')]
    expect(cards[0]!.textContent).toContain('Confirmed by Ana Ruiz, AOMC analyst, 07:54.')
    expect(cards[0]!.textContent).not.toMatch(/2026|UTC/)
    expect(cards[0]!.textContent).not.toContain('Waiting for a person')
    expect(cards[1]!.textContent).toContain('Refused by Ana Ruiz, AOMC analyst, 07:54: The email is from last week.')
  })

  it('shows a confirmation as the server recorded it: the name as saved, the role then, and the time of the story', () => {
    deskStore.set({ desk: real.desk.saved, me: null })
    expect(real.run.explained.explained[0]!.confirmation).toBeNull()
    show([], real.run.confirmed.explained)
    const card = document.querySelector('article')!
    expect(card.textContent).toContain('Confirmed by Ana Ruiz, AOMC analyst, 07:54. Note: The source says so')
    expect(card.textContent).not.toMatch(/2026|UTC/)
    cleanup()
    show([], real.run.explained.explained)
    expect(document.querySelector('article')!.textContent).toContain('Waiting for a person')
  })

  it('asks for a new decision when the explanation changed after the old one', () => {
    show([], [explainedOf({ confirmation: confirmation({ current: false }) })])
    const card = document.querySelector('article')!
    expect(card.textContent).toContain('The explanation changed after this decision. Decide again.')
    expect(card.textContent).toContain('Waiting for a person')
    expect(card.textContent).not.toContain('Confirmed by')
  })

  it('sends the name, the decision and the digest of the explanation when Confirm is used', async () => {
    show([], [explainedOf()])
    fireEvent.click(screen.getByRole('button', { name: 'Confirm 3:Barclays' }))
    type('Your name', '  Ana Ruiz ')
    fireEvent.click(screen.getByRole('button', { name: 'Confirm this reason' }))
    await waitFor(() => expect(api.confirmExplanation).toHaveBeenCalledTimes(1))
    const [day, body] = vi.mocked(api.confirmExplanation).mock.calls[0]!
    expect(day).toBe('practice')
    // What goes over the wire: a note nobody wrote is left out.
    expect(JSON.parse(JSON.stringify(body))).toStrictEqual({ item_id: '3:Barclays', by: 'Ana Ruiz', decision: 'confirmed', digest: 'd1' })
    await waitFor(() => expect(reloadRun).toHaveBeenCalledWith('practice'))
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
  })

  it('needs a name before it sends anything', () => {
    show([], [explainedOf()])
    fireEvent.click(screen.getByRole('button', { name: 'Confirm 3:Barclays' }))
    fireEvent.click(screen.getByRole('button', { name: 'Confirm this reason' }))
    expect(screen.getByRole('alert').textContent).toBe('Type your name. A decision always needs a person.')
    expect(api.confirmExplanation).not.toHaveBeenCalled()
  })

  it('asks why when Refuse is used, then sends the reason', async () => {
    show([], [explainedOf()])
    fireEvent.click(screen.getByRole('button', { name: 'Refuse 3:Barclays' }))
    type('Your name', 'Ana Ruiz')
    fireEvent.click(screen.getByRole('button', { name: 'Refuse this reason' }))
    expect(screen.getByRole('alert').textContent).toBe('Say why you are refusing it.')
    expect(api.confirmExplanation).not.toHaveBeenCalled()
    type('Why are you refusing it?', 'The email is not in the files.')
    fireEvent.click(screen.getByRole('button', { name: 'Refuse this reason' }))
    await waitFor(() => expect(api.confirmExplanation).toHaveBeenCalledWith('practice', { item_id: '3:Barclays', by: 'Ana Ruiz', decision: 'refused', note: 'The email is not in the files.', digest: 'd1' }))
  })

  it('shows what the server says when the explanation changed while the dialog was open', async () => {
    vi.mocked(api.confirmExplanation).mockRejectedValue(new ApiError(409, 'explanation_changed', 'The agent changed this explanation. Read it again.'))
    show([], [explainedOf()])
    fireEvent.click(screen.getByRole('button', { name: 'Confirm 3:Barclays' }))
    type('Your name', 'Ana Ruiz')
    fireEvent.click(screen.getByRole('button', { name: 'Confirm this reason' }))
    expect((await screen.findByRole('alert')).textContent).toBe('The agent changed this explanation. Read it again.')
    expect(reloadRun).toHaveBeenCalledWith('practice')
  })
})

describe("the AI judge's note under a draft", () => {
  const FLAGGED = 'The judge flagged:'
  const noteOf = (text: string) => screen.getByText(text).closest('.notice') as HTMLElement
  const judge = makeJudge()
  /** A draft with the marks the judge kept beside it, for the same text. */
  const marked = (name: string, patch: Partial<Draft> = {}) => draftOf(name, { sha256: 'abc', marks: marksOf(name, judge), ...patch })

  it('lists the questions the draft failed and the ones the runs could not agree on, with the reason', () => {
    show([marked('Financing.md')], [], judge)
    const note = noteOf(FLAGGED)
    expect(within(note).getAllByRole('listitem').map((li) => li.textContent)).toEqual([
      'Is there a clear ask? The ask is there but not to one named person. The runs did not agree (1 pass, 1 fail).',
      'Is a recheck time stated? No time is given for a recheck.',
    ])
    // The questions it passed are not listed, even when one run in three disagreed.
    expect(note.textContent).not.toContain('Is the subject line actionable?')
    expect(note.textContent).not.toContain('Are the facts cited?')
    expect(screen.queryByText('The judge found no problems')).toBeNull()
  })

  it('advises only: Approve and Reject stay as they were', () => {
    show([marked('Financing.md'), marked('Ops.md', { blocked: REASONS })], [], judge)
    expect(screen.getAllByRole('button', { name: 'Approve' })[0]!.getAttribute('aria-disabled')).toBeNull()
    expect(screen.getAllByRole('button', { name: 'Reject' })[0]!.getAttribute('aria-disabled')).toBeNull()
    // A draft the judge likes is still held back by the rules that were there before.
    expect(screen.getAllByRole('button', { name: 'Approve' })[1]!.getAttribute('aria-disabled')).toBe('true')
    expect(screen.getByText('Not ready to approve:')).toBeTruthy()
  })

  it('says it found no problems when every question passed', () => {
    show([marked('Ops.md')], [], judge)
    expect(screen.getByText('The judge found no problems')).toBeTruthy()
    expect(screen.queryByText(FLAGGED)).toBeNull()
  })

  it('says it marked an earlier version when the text changed since, and shows none of its flags', () => {
    show([marked('Financing.md', { sha256: 'changed' }), marked('Ops.md', { sha256: 'changed' })], [], judge)
    expect(screen.getAllByText('The judge marked an earlier version of this draft.')).toHaveLength(2)
    expect(screen.queryByText(FLAGGED)).toBeNull()
    expect(screen.queryByText('The judge found no problems')).toBeNull()
    expect(screen.queryByText('Is a recheck time stated?')).toBeNull()
  })

  it('does not trust a fingerprint that is empty', () => {
    show([marked('Ops.md', { sha256: '', marks: { ...marksOf('Ops.md', judge), sha256: '' } })], [], judge)
    expect(screen.getByText('The judge marked an earlier version of this draft.')).toBeTruthy()
  })

  it('says plainly that the judge has not marked a draft, with or without a judge result, and shows no notice for it', () => {
    show([draftOf('Broker.md', { sha256: 'abc', marks: null })], [], judge)
    expect(screen.getByText('The judge has not marked this draft.')).toBeTruthy()
    expect(document.querySelector('.notice')).toBeNull()
    cleanup()
    show([draftOf('Financing.md', { sha256: 'abc' })], [], null)
    expect(screen.getByText('The judge has not marked this draft.')).toBeTruthy()
    expect(document.querySelector('.notice')).toBeNull()
  })

  it('never reads a draft the judge could not mark as one with no problems', () => {
    show([marked('Risk.md')], [], judge)
    expect(screen.getByText('The judge could not mark this draft.')).toBeTruthy()
    expect(screen.queryByText('The judge found no problems')).toBeNull()
    expect(screen.queryByText(FLAGGED)).toBeNull()
  })

  it('asks for care while the judge is not calibrated, and drops that once it is', () => {
    show([marked('Ops.md')], [], judge)
    expect(noteOf('The judge found no problems').textContent).toContain('Not calibrated, so treat this as a hint.')
    cleanup()
    show([marked('Ops.md')], [], makeJudge({ calibration: { status: 'calibrated', overall_agreement: 0.9, labelled_drafts: 20, checked_at: null } }))
    expect(noteOf('The judge found no problems').textContent).not.toContain('Not calibrated')
  })
})

describe('the judge\'s marks beside each draft, as the server sent them', () => {
  it('says what the judge found beside every draft, from the marks the server keeps beside each draft', () => {
    const run = real.run.judged
    expect(run.drafts.every((d) => d.marks !== null)).toBe(true)
    show(run.drafts, [], run.judge)
    expect(screen.getAllByText('The judge found no problems')).toHaveLength(run.drafts.length)
    expect(screen.getAllByText('Not calibrated, so treat this as a hint.').length).toBeGreaterThan(0)
  })

  it('says plainly that there are no marks for a draft before the judge has run', () => {
    const run = real.run.saved
    expect(run.drafts.every((d) => d.marks === null)).toBe(true)
    show(run.drafts, [], run.judge)
    expect(screen.getAllByText('The judge has not marked this draft.')).toHaveLength(run.drafts.length)
  })

  it('says the judge marked an earlier version when a draft changed after it was marked', () => {
    const run = real.run.judged
    show([{ ...run.drafts[0]!, sha256: 'changed' }, ...run.drafts.slice(1)], [], run.judge)
    expect(screen.getAllByText('The judge marked an earlier version of this draft.')).toHaveLength(1)
  })
})

