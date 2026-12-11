import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../../../../shared/api'
import { ApiError } from '../../../../shared/api/errors'
import { ANSWER_LINES } from '../../../chapters/content'
import { real } from '../../../test/real'
import { AnswersForm, keyOf } from './AnswersForm'
import { LimitForm, limitProblem } from './LimitForm'
import { NoteForm } from './NoteForm'
import { RecheckForm } from './RecheckForm'
import { ScheduleForm } from './ScheduleForm'

vi.mock('../../../../shared/api', () => ({ api: { putSetting: vi.fn(), putSchedule: vi.fn(), putAnswerKey: vi.fn() } }))

// The owners of the routing table and the outcome states are the ones the server sends with `GET /api/meta`.
const ROUTING_OWNERS = real.meta.owners
const STATES = real.meta.states
const setting = real.settings.set.find((s) => s.key === 'borrow.min_approval_ratio')!

beforeEach(() => {
  localStorage.clear()
  sessionStorage.clear()
  vi.mocked(api.putSetting).mockResolvedValue(setting)
  vi.mocked(api.putSchedule).mockResolvedValue({ jobs: [], next: [], is_example: false })
  vi.mocked(api.putAnswerKey).mockResolvedValue({ ok: true })
})
afterEach(() => {
  cleanup()
  vi.clearAllMocks()
})

const type = (label: RegExp | string, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } })
const press = async (name: string) => { await act(async () => { fireEvent.click(screen.getByRole('button', { name })) }) }

describe('the borrow limit form', () => {
  it('wants a share from 0.01 to 1.00', () => {
    for (const bad of ['', 'abc', '0', '1.5']) expect(limitProblem(bad), bad).toMatch(/0\.01 to 1\.00/)
    for (const good of ['0.85', '1', '0.01']) expect(limitProblem(good), good).toBeNull()
  })

  it('saves the limit with a name and a reason, and says who set it', async () => {
    const onSaved = vi.fn()
    render(<LimitForm onSaved={onSaved} />)
    type('Lowest share of a borrow request you accept', '0.85')
    type('Your name', 'Ana Ruiz')
    type('Why (optional)', "Use the room's number from the poll.")
    await press('Save the limit')
    expect(api.putSetting).toHaveBeenCalledWith({ key: 'borrow.min_approval_ratio', value: 0.85, by: 'Ana Ruiz', why: "Use the room's number from the poll." })
    expect(onSaved).toHaveBeenCalledTimes(1)
    expect(screen.getByRole('status').textContent).toContain('set by Ana Ruiz')
  })

  it('does not send anything without a share or a name, and never fills a name in', async () => {
    render(<LimitForm onSaved={() => undefined} />)
    expect((screen.getByLabelText('Your name') as HTMLInputElement).value).toBe('')
    await press('Save the limit')
    expect(api.putSetting).not.toHaveBeenCalled()
    expect(screen.getByRole('alert').textContent).toMatch(/0\.01 to 1\.00/)
    type('Lowest share of a borrow request you accept', '0.85')
    await press('Save the limit')
    expect(screen.getByRole('alert').textContent).toMatch(/type your name/i)
  })

  it('shows what the server says when it refuses', async () => {
    vi.mocked(api.putSetting).mockRejectedValue(new ApiError(400, 'bad_value', 'The limit must be above 0 and at most 1.'))
    render(<LimitForm onSaved={() => undefined} />)
    type('Lowest share of a borrow request you accept', '0.85')
    type('Your name', 'Ana Ruiz')
    await press('Save the limit')
    expect(screen.getByRole('alert').textContent).toBe('The limit must be above 0 and at most 1.')
  })
})

describe('the name in the forms', () => {
  it('is typed once: the next form starts with it, and a name that is typed in one is the next one\'s', async () => {
    render(<LimitForm onSaved={() => undefined} />)
    expect((screen.getByLabelText('Your name') as HTMLInputElement).value).toBe('')
    type('Your name', 'Ana Ruiz')
    cleanup()
    render(<RecheckForm clock="07:45" onSaved={() => undefined} />)
    expect((screen.getByLabelText('Your name') as HTMLInputElement).value).toBe('Ana Ruiz')
    type('Your name', 'Ben Okoye')
    cleanup()
    render(<ScheduleForm schedule={null} onSaved={() => undefined} />)
    expect((screen.getByLabelText('Your name') as HTMLInputElement).value).toBe('Ben Okoye')
  })
})

describe('the recheck form', () => {
  it('offers 5 or 10 minutes after the check, both before London opens, starts at 10, and saves the choice under a name', async () => {
    render(<RecheckForm clock="07:45" onSaved={() => undefined} />)
    const select = screen.getByLabelText('Check UBS again after') as HTMLSelectElement
    expect(within(select).getAllByRole('option').map((o) => o.textContent)).toEqual(['5 minutes, at 07:50', '10 minutes, at 07:55'])
    expect(select.value).toBe('10')
    type('Your name', 'Ana Ruiz')
    await press('Save when to check again')
    expect(api.putSetting).toHaveBeenCalledWith({ key: 'recheck.borrow_broker_side', value: 10, by: 'Ana Ruiz' })
    expect(screen.getByText('Saved: check again at 07:55, set by Ana Ruiz.')).toBeTruthy()
  })

  it('saves 5 minutes when that is picked', async () => {
    render(<RecheckForm clock="07:45" onSaved={() => undefined} />)
    type('Check UBS again after', '5')
    type('Your name', 'Ana Ruiz')
    await press('Save when to check again')
    expect(api.putSetting).toHaveBeenCalledWith({ key: 'recheck.borrow_broker_side', value: 5, by: 'Ana Ruiz' })
  })
})

describe('the schedule form', () => {
  it('starts with London at 07:00 and New York at 13:30, saves a job for each, and lists the next five runs', async () => {
    const schedule = { jobs: [], is_example: false, next: [{ job: 'London', at: '2026-12-01T07:00:00Z', local: 'Tue 1 Dec 07:00 UTC' }, { job: 'New York', at: '2026-12-01T13:30:00Z', local: 'Tue 1 Dec 13:30 UTC' }] }
    render(<ScheduleForm schedule={schedule} onSaved={() => undefined} />)
    expect((screen.getByLabelText('London runs at') as HTMLInputElement).value).toBe('07:00')
    expect((screen.getByLabelText('New York runs at') as HTMLInputElement).value).toBe('13:30')
    type('Your name', 'Ana Ruiz')
    await press('Save when it runs')
    expect(api.putSchedule).toHaveBeenCalledWith({ by: 'Ana Ruiz', jobs: [{ name: 'London', at: '07:00', steps: ['run', 'agent', 'cite'] }, { name: 'New York', at: '13:30', steps: ['recheck'] }] })
    expect(within(screen.getByRole('list')).getAllByRole('listitem').map((li) => li.textContent)).toEqual(['London Tue 1 Dec 07:00 UTC', 'New York Tue 1 Dec 13:30 UTC'])
    expect(screen.getByText('./pm schedule start')).toBeTruthy()
  })

  it('does not list the runs of the example schedule as if a person had set them', () => {
    render(<ScheduleForm schedule={{ jobs: [], is_example: true, next: [{ job: 'London', at: '2026-12-01T07:00:00Z' }] }} onSaved={() => undefined} />)
    expect(screen.queryByText('The next five runs')).toBeNull()
  })

  it('reads the times the schedule already holds', () => {
    render(<ScheduleForm schedule={{ jobs: [{ name: 'London', at: '06:30', steps: ['run'] }], next: [], is_example: false }} onSaved={() => undefined} />)
    expect((screen.getByLabelText('London runs at') as HTMLInputElement).value).toBe('06:30')
  })
})

describe('the answer key of five lines', () => {
  const choose = (line: string, kind: 'outcome' | 'owner', value: string) => fireEvent.change(screen.getByRole('combobox', { name: `${line}: ${kind}` }), { target: { value } })
  const OUTCOMES = ['missing_evidence', 'discrepancy', 'discrepancy', 'discrepancy', 'not_yet_due']
  const OWNERS = ['Broker', 'Broker', 'Execution desk', 'Platform Support', 'ATI']

  it('has the five lines and wants an outcome and an owner for each before it saves', async () => {
    render(<AnswersForm day="practice" answerKey={null} owners={ROUTING_OWNERS} states={STATES} onSaved={() => undefined} />)
    expect(screen.getAllByRole('group')).toHaveLength(5)
    await press('Save my answers')
    expect(screen.getByRole('alert').textContent).toBe('Choose an outcome and an owner for every line.')
    expect(api.putAnswerKey).not.toHaveBeenCalled()
  })

  it('saves one expected finding for each line, with the outcome and the owner chosen from lists', async () => {
    const onSaved = vi.fn()
    render(<AnswersForm day="practice" answerKey={null} owners={ROUTING_OWNERS} states={STATES} onSaved={onSaved} />)
    ANSWER_LINES.forEach((line, i) => { choose(line.label, 'outcome', OUTCOMES[i]!); choose(line.label, 'owner', OWNERS[i]!) })
    type('Your name', 'Ana Ruiz')
    await press('Save my answers')
    const sent = vi.mocked(api.putAnswerKey).mock.calls[0]!
    expect(sent[0]).toBe('practice')
    expect(sent[2]).toBe('Ana Ruiz')
    expect(sent[1].expected_findings.map((f) => [f.name, f.state, f.owner_contains])).toEqual([
      ['UBS approval empty', 'missing_evidence', 'Broker'],
      ['J.P. Morgan 0.80', 'discrepancy', 'Broker'],
      ['AAPL restriction not live', 'discrepancy', 'Execution desk'],
      ['London market data Critical alert', 'discrepancy', 'Platform Support'],
      ['US order router (ENG-003)', 'not_yet_due', 'ATI'],
    ])
    expect(onSaved).toHaveBeenCalledTimes(1)
    expect(screen.getByRole('status').textContent).toContain('blocked from reading your answers')
  })

  const fill = () => ANSWER_LINES.forEach((line, i) => { choose(line.label, 'outcome', OUTCOMES[i]!); choose(line.label, 'owner', OWNERS[i]!) })

  it('wants your name too, never fills it in, and refuses the hint words', async () => {
    render(<AnswersForm day="practice" answerKey={null} owners={ROUTING_OWNERS} states={STATES} onSaved={() => undefined} />)
    expect((screen.getByLabelText('Your name') as HTMLInputElement).value).toBe('')
    fill()
    await press('Save my answers')
    expect(screen.getByRole('alert').textContent).toBe('Type your name. A decision always needs a person.')
    type('Your name', 'name')
    await press('Save my answers')
    expect(screen.getByRole('alert').textContent).toBe('Type your own name, not the hint.')
    expect(api.putAnswerKey).not.toHaveBeenCalled()
  })

  it('starts with the last name typed anywhere in the app, and shows what the server says when it refuses', async () => {
    sessionStorage.setItem('pm-name', 'Ana Ruiz')
    vi.mocked(api.putAnswerKey).mockRejectedValue(new ApiError(400, 'name_needed', 'Say who you are: type your own name.'))
    render(<AnswersForm day="practice" answerKey={null} owners={ROUTING_OWNERS} states={STATES} onSaved={() => undefined} />)
    expect((screen.getByLabelText('Your name') as HTMLInputElement).value).toBe('Ana Ruiz')
    fill()
    await press('Save my answers')
    expect(screen.getByRole('status').textContent).toBe('Say who you are: type your own name.')
  })

  it('offers the outcome states the server names, in its order, and none the server did not name', () => {
    render(<AnswersForm day="practice" answerKey={null} owners={ROUTING_OWNERS} states={['discrepancy', 'completed', 'a_state_from_the_future']} onSaved={() => undefined} />)
    const options = () => within(screen.getByRole('combobox', { name: 'UBS approval empty: outcome' })).getAllByRole('option').map((o) => o.textContent)
    expect(options()).toEqual(['Choose', 'Discrepancy', 'Completed'])
    cleanup()
    render(<AnswersForm day="practice" answerKey={null} owners={ROUTING_OWNERS} states={[]} onSaved={() => undefined} />)
    expect(options()).toEqual(['Choose'])
    cleanup()
    render(<AnswersForm day="practice" answerKey={null} owners={ROUTING_OWNERS} states={STATES} onSaved={() => undefined} />)
    expect(options()).toHaveLength(8)
  })

  const ownerOptions = () => within(screen.getByRole('combobox', { name: 'UBS approval empty: owner' })).getAllByRole('option').map((o) => o.textContent)

  it('lists the owners the server names, in the order of the routing table', () => {
    render(<AnswersForm day="practice" answerKey={null} owners={['Zeta desk', 'Alpha desk']} states={STATES} onSaved={() => undefined} />)
    expect(ownerOptions()).toEqual(['Choose', 'Zeta desk', 'Alpha desk'])
  })

  it('lists no owner the server did not name, and keeps a saved owner that is not in the list', () => {
    render(<AnswersForm day="practice" answerKey={null} owners={[]} states={STATES} onSaved={() => undefined} />)
    expect(ownerOptions()).toEqual(['Choose'])
    cleanup()
    const saved = { expected_findings: [{ name: 'UBS approval empty', item_ids_any: ['3:UBS'], state: 'missing_evidence' as const, owner_contains: 'Old desk' }], expected_reviews: [], written: null }
    render(<AnswersForm day="practice" answerKey={saved} owners={['Broker']} states={STATES} onSaved={() => undefined} />)
    expect(ownerOptions()).toEqual(['Choose', 'Broker', 'Old desk'])
    expect((screen.getByRole('combobox', { name: 'UBS approval empty: owner' }) as HTMLSelectElement).value).toBe('Old desk')
  })

  it('comes back with the answers a person saved before', () => {
    const answers = Object.fromEntries(ANSWER_LINES.map((l, i) => [l.id, { state: OUTCOMES[i] as never, owner: OWNERS[i]! }]))
    render(<AnswersForm day="practice" answerKey={{ ...keyOf(answers), written: null }} owners={ROUTING_OWNERS} states={STATES} onSaved={() => undefined} />)
    expect((screen.getByRole('combobox', { name: 'US order router (ENG-003): outcome' }) as HTMLSelectElement).value).toBe('not_yet_due')
    expect((screen.getByRole('combobox', { name: 'UBS approval empty: owner' }) as HTMLSelectElement).value).toBe('Broker')
  })
})

describe('a note box', () => {
  it('is labelled by its question, keeps what is written in this browser only, and gives it back', () => {
    const view = render(<NoteForm id="script-gap" question="Which morning question can't the script answer?" />)
    type("Which morning question can't the script answer?", 'Who has acknowledged the alerts?')
    expect(localStorage.getItem('pm-note-script-gap')).toBe('Who has acknowledged the alerts?')
    expect(screen.getByText('Saved in this browser only.')).toBeTruthy()
    view.unmount()
    render(<NoteForm id="script-gap" question="Which morning question can't the script answer?" />)
    expect((screen.getByLabelText(/^Which morning question/) as HTMLTextAreaElement).value).toBe('Who has acknowledged the alerts?')
  })
})
