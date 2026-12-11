import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { ActivityEvent, RunState, RunStep } from '../../../shared/api/types'
import { timeUtc } from '../../../shared/lib/format'
import { event, practiceRun } from '../../test/practiceFixtures'
import { WhatRan } from './WhatRan'

afterEach(cleanup)

const read = (seq: number, path: string, patch: Partial<ActivityEvent> = {}) => event(seq, `read ${path}`, { kind: 'read', actor: 'prices-positions', ...patch })
const wrote = (seq: number, path: string, patch: Partial<ActivityEvent> = {}) => event(seq, `wrote ${path}`, { kind: 'write', actor: 'agent', ...patch })
const stopped = (seq: number, text = 'was blocked from reading /etc/hosts', patch: Partial<ActivityEvent> = {}) => event(seq, text, { kind: 'blocked', blocked: true, actor: 'agent', ...patch })
const csv = (name: string) => `inputs/practice/${name}.csv`
/** The call that ran the code checks, as the guard logs it when the command is typed. */
const typed = (seq: number, command = 'python3 -m premarket run practice', patch: Partial<ActivityEvent> = {}) => event(seq, `ran ${command}`, { kind: 'command', actor: 'agent', ...patch })
/** The same checks, run by the app's own button: the engine's line. */
const pressed = (seq: number, text = 'ran steps 1 to 6 for practice') => event(seq, text, { source: 'engine', kind: 'command', actor: 'engine' })

/** The page of a prompt, where the session's own Claude is Claude Code in the terminal. */
const show = (activity: ActivityEvent[], run: RunState | null = null, day = 'practice', onOpenFile = vi.fn(), lead = 'Claude Code') => {
  render(<WhatRan run={run} day={day} activity={activity} lead={lead} onOpenFile={onOpenFile} />)
  return onOpenFile
}
const region = () => screen.getByRole('region', { name: 'Documents and logs' })
/** What one line of the documents lists: "Opened" or "Written", in the order shown. */
const listed = (label: RegExp) => Array.from(within(region()).getByText(label).querySelectorAll('.cite')).map((c) => c.textContent)
const calls = () => within(within(region()).getByRole('list', { name: /^The last (call|\d+ calls)/ })).getAllByRole('listitem')

describe('when nothing has run', () => {
  it('says so, and what will appear here, when there is no call and no run', () => {
    show([])
    expect(region().querySelector('.happened-todo')!.textContent).toBe('Nothing has run in this exercise yet. The files that are opened and written, and the log of every call, appear here.')
    expect(within(region()).queryByRole('list')).toBeNull()
    expect(within(region()).queryByText('Documents')).toBeNull()
    expect(within(region()).getByRole('heading', { level: 2 }).textContent).toBe('Documents · Logs')
  })

  it('says the log of calls could not be read, and to reload the page, when it could not', () => {
    render(<WhatRan run={null} day="practice" activity={[]} lead="Claude Code" unread onOpenFile={vi.fn()} />)
    expect(region().querySelector('.happened-todo')!.textContent).toBe('The log of calls could not be read. Reload the page: until then nothing that runs can show here.')
    expect(within(region()).queryByText(/^Nothing has run in this exercise yet/)).toBeNull()
    expect(within(region()).getByRole('heading', { level: 2 }).textContent).toBe('Documents · Logs')
    cleanup()
    render(<WhatRan run={practiceRun()} day="practice" activity={[]} lead="lead" unread onOpenFile={vi.fn()} />)   // a run on disk says nothing about this exercise
    expect(region().querySelector('.happened-todo')!.textContent).toBe('The log of calls could not be read. Reload the page: until then nothing that runs can show here.')
    expect(region().querySelector('details')).toBeNull()
  })

  it('says so for a run that has not run, and for calls that were no work of Claude Code or the agents', () => {
    show([event(1, 'saved who they are: Ana Ruiz', { source: 'person', kind: 'decision', actor: 'Ana Ruiz' })], practiceRun({ run: null }))
    expect(within(region()).getByText(/^Nothing has run in this exercise yet/)).toBeTruthy()
  })
})

describe('the documents', () => {
  it('lists the files that were opened, and the files that were written, apart, newest first', () => {
    show([read(1, csv('alerts_check')), read(2, csv('borrow_check')), wrote(3, 'runs/practice/findings.json'), read(4, 'inputs/practice/context/releases.md'), wrote(5, 'runs/practice/drafts/Broker.md')])
    expect(listed(/^Opened/)).toEqual(['inputs/practice/context/releases.md', csv('borrow_check'), csv('alerts_check')])
    expect(listed(/^Written/)).toEqual(['runs/practice/drafts/Broker.md', 'runs/practice/findings.json'])
  })

  it('lists a file Claude Code asked the person to let it change apart from the written ones: the person may have said no', () => {
    const askedFor = (seq: number, path: string) => event(seq, `asked to edit ${path}`, { kind: 'write', actor: 'agent', asked: true })
    show([wrote(1, 'runs/practice/findings.json'), askedFor(2, 'tests/test_borrow_rule.py'), event(3, 'asked to write premarket/checks/check_03_borrow.py', { kind: 'write', actor: 'agent', asked: true })])
    expect(listed(/^Written/)).toEqual(['runs/practice/findings.json'])
    expect(listed(/^Asked to change, yours to allow/)).toEqual(['premarket/checks/check_03_borrow.py', 'tests/test_borrow_rule.py'])
    expect(calls().map((li) => li.textContent)).toContain('07:50:02Z Claude Code asked to edit tests/test_borrow_rule.py')
  })

  it('has no line for files it asked about when it asked about none, and no Written line when every write was one it asked about', () => {
    show([wrote(1, 'runs/practice/findings.json')])
    expect(within(region()).queryByText(/^Asked to change/)).toBeNull()
    cleanup()
    show([event(1, 'asked to edit tests/test_borrow_rule.py', { kind: 'write', actor: 'agent', asked: true })])
    expect(within(region()).queryByText(/^Written/)).toBeNull()
    expect(listed(/^Asked to change, yours to allow/)).toEqual(['tests/test_borrow_rule.py'])
  })

  it('lists a file once, where its newest call puts it', () => {
    show([read(1, csv('alerts_check')), read(2, csv('borrow_check')), read(3, csv('alerts_check')), read(4, csv('trading_hours')), wrote(5, 'runs/practice/findings.json'), wrote(6, 'runs/practice/findings.json')])
    expect(listed(/^Opened/)).toEqual([csv('trading_hours'), csv('alerts_check'), csv('borrow_check')])
    expect(listed(/^Written/)).toEqual(['runs/practice/findings.json'])
  })

  it('lists twelve files at most, the newest twelve', () => {
    const files = Array.from({ length: 15 }, (_, i) => `file_${String(i + 1).padStart(2, '0')}`)
    show([...files.map((f, i) => read(i + 1, csv(f))), ...files.map((f, i) => wrote(i + 20, `runs/practice/${f}.json`))])
    expect(listed(/^Opened/)).toEqual(files.slice(3).reverse().map(csv))
    expect(listed(/^Written/)).toEqual(files.slice(3).reverse().map((f) => `runs/practice/${f}.json`))
  })

  it('lists only what was opened or written: a search, a command, a hand-over and a blocked call are not files', () => {
    show([
      event(1, 'searched for "threads" in runs/practice/evidence.json', { kind: 'search' }),
      event(2, 'ran python3 -m premarket run practice', { kind: 'command' }),
      event(3, 'handed work to prices-positions', { kind: 'delegate' }),
      stopped(4),
      event(5, 'wrote runs/practice/readiness_pack.md was blocked', { kind: 'blocked', blocked: true }),
    ])
    expect(within(region()).queryByText(/^Opened/)).toBeNull()
    expect(within(region()).queryByText(/^Written/)).toBeNull()
  })

  it('lists what Claude Code and the agents did, and not what a person or the engine did', () => {
    show([
      event(1, 'read inputs/practice/by_person.csv', { source: 'person', kind: 'read', actor: 'Ana Ruiz' }),
      event(2, 'wrote runs/practice/run.json', { source: 'engine', kind: 'write', actor: 'engine' }),
      read(3, csv('alerts_check'), { source: 'agent' }),
    ])
    expect(listed(/^Opened/)).toEqual([csv('alerts_check')])
    expect(within(region()).queryByText(/^Written/)).toBeNull()
  })

  it('opens a CSV of the day with its name and no line, from a button', () => {
    const onOpenFile = show([read(1, csv('alerts_check'))])
    fireEvent.click(within(region()).getByRole('button', { name: `Open ${csv('alerts_check')}` }))
    expect(onOpenFile).toHaveBeenCalledTimes(1)
    expect(onOpenFile).toHaveBeenCalledWith({ file: 'alerts_check.csv', line: null })
  })

  it('opens the CSV of the day the page is on, and no other day\'s', () => {
    const onOpenFile = show([read(1, 'inputs/sample_day/alerts_check.csv'), read(2, csv('borrow_check'))], null, 'sample_day')
    fireEvent.click(within(region()).getByRole('button', { name: 'Open inputs/sample_day/alerts_check.csv' }))
    expect(onOpenFile).toHaveBeenCalledWith({ file: 'alerts_check.csv', line: null })
    expect(within(region()).queryByRole('button', { name: `Open ${csv('borrow_check')}` })).toBeNull()
    expect(listed(/^Opened/)).toEqual([csv('borrow_check'), 'inputs/sample_day/alerts_check.csv'])
  })

  it('says a file that is not a CSV of the day as plain text: the notes, the answers the agents wrote, and the files of the run', () => {
    show([read(1, 'inputs/practice/context/releases.md'), read(2, 'runs/practice/run.json'), wrote(3, 'runs/practice/findings.json')])
    expect(within(region()).queryAllByRole('button')).toHaveLength(0)
    expect(listed(/^Opened/)).toEqual(['runs/practice/run.json', 'inputs/practice/context/releases.md'])
  })

  it('folds away the files the checks read, closed, each with its rows, and opens one by its name with no line', () => {
    const onOpenFile = show([typed(1)], practiceRun())
    const fold = region().querySelector('.evidence-part details') as HTMLDetailsElement
    expect(fold.open).toBe(false)
    expect(within(fold).getByText('The checks read 22 files')).toBeTruthy()
    const first = within(fold).getByRole('button', { name: 'Open alerts_check.csv' })
    expect(first.textContent).toBe('alerts_check.csv · 5 rows')
    fireEvent.click(first)
    expect(onOpenFile).toHaveBeenCalledWith({ file: 'alerts_check.csv', line: null })
  })

  it('says one row, not one rows', () => {
    const run = practiceRun()
    show([typed(1)], { ...run, run: { ...run.run!, inputs: [{ file: 'one.csv', rows: 1, sha256: 'a' }, { file: 'two.csv', rows: 2, sha256: 'b' }] } })
    expect(screen.getByRole('button', { name: 'Open one.csv' }).textContent).toBe('one.csv · 1 row')
    expect(screen.getByRole('button', { name: 'Open two.csv' }).textContent).toBe('two.csv · 2 rows')
  })
})

describe('the logs', () => {
  it('lists the calls with when, who made each, and what it was, oldest first', () => {
    show([
      event(1, 'ran python3 -m premarket run practice', { actor: 'agent' }),
      read(2, csv('alerts_check'), { actor: 'systems-connectivity' }),
      wrote(3, 'runs/practice/findings.json', { actor: '' }),
    ])
    const rows = calls()
    expect(rows.map((r) => r.textContent)).toEqual([
      '07:50:01Z Claude Code ran python3 -m premarket run practice',
      `07:50:02Z systems-connectivity read ${csv('alerts_check')}`,
      '07:50:03Z Claude Code wrote runs/practice/findings.json',   // a call with no name is the session's own Claude's
    ])
    expect(within(region()).getByRole('list', { name: 'The last 3 calls' })).toBeTruthy()
  })

  it('names the session\'s own Claude as what it is on the page, and leaves a helper and the engine their own names', () => {
    const lines = [
      event(1, 'ran python3 -m premarket cite practice', { actor: 'agent' }),
      read(2, csv('borrow_check'), { actor: 'prices-positions' }),
      event(3, 'checked the citations for practice: 14 of 14 found', { source: 'engine', actor: 'engine' }),
      wrote(4, 'runs/practice/findings.json', { actor: '' }),
    ]
    const who = () => calls().map((r) => r.querySelector('b')!.textContent!.trim())
    show(lines)
    expect(who()).toEqual(['Claude Code', 'prices-positions', 'engine', 'Claude Code'])
    cleanup()
    show(lines, null, 'practice', vi.fn(), 'lead')   // the page that starts the agents
    expect(who()).toEqual(['lead', 'prices-positions', 'engine', 'lead'])
    expect(calls()[0]!.textContent).toBe('07:50:01Z lead ran python3 -m premarket cite practice')
    expect(within(region()).queryByText('agent')).toBeNull()   // the log's own word for it is never printed
  })

  it('says the last call for one call, and the last 2 calls for two', () => {
    show([read(1, csv('alerts_check'))])
    expect(calls()).toHaveLength(1)
    expect(within(region()).getByRole('list', { name: 'The last call' })).toBeTruthy()
    cleanup()
    show([stopped(1)])
    expect(within(region()).getByRole('list', { name: 'The last call, 1 stopped' })).toBeTruthy()
    cleanup()
    show([read(1, csv('alerts_check')), read(2, csv('borrow_check'))])
    expect(within(region()).getByRole('list', { name: 'The last 2 calls' })).toBeTruthy()
  })

  it('shows the last twelve calls, and says how many', () => {
    show(Array.from({ length: 15 }, (_, i) => event(i + 1, `ran step ${i + 1}`)))
    const rows = calls()
    expect(rows).toHaveLength(12)
    expect(rows[0]!.textContent).toContain('ran step 4')
    expect(rows[11]!.textContent).toContain('ran step 15')
    expect(within(region()).getByRole('list', { name: 'The last 12 calls' })).toBeTruthy()
  })

  it('shows what the engine ran in the log, and not as a file', () => {
    show([event(1, 'ran steps 1 to 6 for practice at 07:45', { source: 'engine', actor: 'engine' }), read(2, csv('alerts_check'))])
    expect(calls().map((r) => r.textContent)).toEqual(['07:50:01Z engine ran steps 1 to 6 for practice at 07:45', `07:50:02Z prices-positions read ${csv('alerts_check')}`])
    expect(listed(/^Opened/)).toEqual([csv('alerts_check')])
  })

  it('leaves a person\'s own steps out of the log', () => {
    show([event(1, 'saved who they are: Ana Ruiz, AOMC analyst', { source: 'person', kind: 'decision', actor: 'Ana Ruiz' }), read(2, csv('alerts_check'))])
    expect(calls()).toHaveLength(1)
    expect(within(region()).queryByText(/saved who they are/)).toBeNull()
  })

  it('marks a call the guard stopped with a stopped chip, and counts it in the name of the list', () => {
    show([read(1, csv('alerts_check')), stopped(2), read(3, csv('borrow_check'))])
    const rows = calls()
    expect(within(rows[1]!).getByText('stopped').className).toContain('chip')
    expect(rows[1]!.getAttribute('data-blocked')).toBe('true')
    expect(within(rows[0]!).queryByText('stopped')).toBeNull()
    expect(within(rows[2]!).queryByText('stopped')).toBeNull()
    expect(within(region()).getByRole('list', { name: 'The last 3 calls, 1 stopped' })).toBeTruthy()
  })

  it('does not call a call stopped that the engine\'s own rule held, or one the stop check let through', () => {
    show([
      event(1, 'held the run: The last write (findings.json) is later than the last number check.', { kind: 'blocked', blocked: true, actor: 'stop check' }),
      event(2, 'let the run end', { kind: 'finish', actor: 'stop check' }),
    ])
    expect(within(region()).queryByText('stopped')).toBeNull()
    expect(within(region()).getByRole('list', { name: 'The last 2 calls' })).toBeTruthy()
  })

  it('keeps a stopped call that is older than the last twelve calls, in the list and in the count', () => {
    show([stopped(1), ...Array.from({ length: 13 }, (_, i) => event(i + 2, `ran step ${i + 1}`))])
    const rows = calls()
    expect(rows).toHaveLength(13)
    expect(rows[0]!.textContent).toContain('was blocked from reading /etc/hosts')
    expect(rows[0]!.getAttribute('data-blocked')).toBe('true')
    expect(within(rows[0]!).getByText('stopped').className).toContain('chip')
    expect(rows[1]!.textContent).toContain('ran step 2')   // then the last twelve, oldest first
    expect(rows[12]!.textContent).toContain('ran step 13')
    expect(rows.some((r) => r.textContent!.endsWith('ran step 1'))).toBe(false)   // a call that was not stopped is dropped for being old
    expect(within(region()).getByRole('list', { name: 'The last 12 calls and the stopped ones before them, 1 stopped' })).toBeTruthy()
    expect(within(region()).getAllByText('stopped')).toHaveLength(1)
  })

  it('counts every stopped call it lists: the ones among the last twelve and the ones before them', () => {
    show([stopped(1), ...Array.from({ length: 12 }, (_, i) => event(i + 2, `ran step ${i + 1}`)), stopped(14)])
    expect(calls()).toHaveLength(13)
    expect(within(region()).getByRole('list', { name: 'The last 12 calls and the stopped ones before them, 2 stopped' })).toBeTruthy()
    expect(within(region()).getAllByText('stopped')).toHaveLength(2)
  })

  it('says only the last twelve calls when every stopped call is among them', () => {
    show([...Array.from({ length: 13 }, (_, i) => event(i + 1, `ran step ${i + 1}`)), stopped(14)])
    expect(calls()).toHaveLength(12)
    expect(within(region()).getByRole('list', { name: 'The last 12 calls, 1 stopped' })).toBeTruthy()
  })

})

describe('the last run of the checks', () => {
  const startedAt = timeUtc(practiceRun().run!.started_at)   // the time the recorded run began: it changes each time the fixtures are captured again
  const step = (n: number, who: RunStep['who'], status: RunStep['status'], summary: string): RunStep => ({ n, key: `s${n}`, name: `Step ${n}`, who, status, summary })

  it('folds its command and the steps it took away, closed, with how many steps and when', () => {
    const run = practiceRun()
    show([typed(1)], run)
    const fold = Array.from(region().querySelectorAll('details')).find((d) => d.textContent?.includes('The run of the checks'))!
    expect(fold.open).toBe(false)
    expect(fold.querySelector('summary')!.textContent).toBe(`The run of the checks · 6 steps, ${startedAt}`)
    expect(fold.querySelector('.evidence-cmd')!.textContent).toBe('$ python3 -m premarket run practice')
    expect(Array.from(fold.querySelectorAll('.evidence-steps li')).map((li) => li.textContent)).toEqual(run.steps.filter((s) => s.status === 'done' && s.who === 'code').map((s) => `${s.name}. ${s.summary}`))
  })

  it('lists the steps that code finished with something to say, and no step of the agents, a person, or one not run yet', () => {
    const run = practiceRun({ steps: [
      step(1, 'code', 'done', 'auto-phase run for practice'),
      step(2, 'code', 'done', ''),
      step(3, 'code', 'done', '22 files, 105 rows'),
      step(4, 'agent', 'done', 'The agents looked into 6 flags'),
      step(5, 'code', 'idle', 'not run yet'),
      step(6, 'code', 'done', '18 checks ran in code'),
      step(7, 'person', 'waiting', 'waiting for a person'),
    ] })
    show([typed(1)], run)
    expect(screen.getByText(/^The run of the checks · 3 steps/)).toBeTruthy()
    expect(Array.from(region().querySelectorAll('.evidence-steps li')).map((li) => li.textContent)).toEqual(['Step 1. auto-phase run for practice', 'Step 3. 22 files, 105 rows', 'Step 6. 18 checks ran in code'])
  })

  it('says one step, not one steps, and six steps for six', () => {
    show([typed(1)], practiceRun({ steps: [step(1, 'code', 'done', 'auto-phase run for practice')] }))
    expect(screen.getByText(/^The run of the checks · /).textContent).toBe(`The run of the checks · 1 step, ${startedAt}`)
    cleanup()
    show([typed(1)], practiceRun())
    expect(screen.getByText(/^The run of the checks · /).textContent).toBe(`The run of the checks · 6 steps, ${startedAt}`)
    cleanup()
    show([typed(1)], practiceRun({ steps: [step(1, 'agent', 'done', 'not code\'s')] }))
    expect(screen.getByText(/^The run of the checks · /).textContent).toBe(`The run of the checks · 0 steps, ${startedAt}`)
  })

  it('shows the command as the log has it: the day that was typed, and the words after it', () => {
    show([typed(1, 'python3 -m premarket run sample_day --at 07:45')], practiceRun(), 'sample_day')
    expect(region().querySelector('.evidence-cmd')!.textContent).toBe('$ python3 -m premarket run sample_day --at 07:45')
  })

  it('shows the run when a call of this exercise typed the command of the checks, with that command under it', () => {
    show([read(1, csv('alerts_check')), typed(2), wrote(3, 'runs/practice/findings.json')], practiceRun())
    const fold = Array.from(region().querySelectorAll('details')).find((d) => d.textContent?.includes('The run of the checks'))!
    expect(fold.querySelector('summary')!.textContent).toBe(`The run of the checks · 6 steps, ${startedAt}`)
    expect(fold.querySelector('.evidence-cmd')!.textContent).toBe('$ python3 -m premarket run practice')
    expect(fold.querySelector('.evidence-cmd span')!.getAttribute('aria-hidden')).toBe('true')   // the prompt sign is not read out
    expect(within(region()).getByText('The checks read 22 files')).toBeTruthy()
    expect(calls()).toHaveLength(3)
  })

  it('shows the run with no command line when the app\'s own button ran the checks', () => {
    const run = practiceRun()
    show([pressed(1)], run)
    const fold = Array.from(region().querySelectorAll('details')).find((d) => d.textContent?.includes('The run of the checks'))!
    expect(fold.querySelector('summary')!.textContent).toBe(`The run of the checks · 6 steps, ${startedAt}`)
    expect(region().querySelector('.evidence-cmd')).toBeNull()
    expect(within(region()).queryByText(/python3 -m premarket/)).toBeNull()   // nothing was typed, so no command is said
    expect(Array.from(fold.querySelectorAll('.evidence-steps li')).map((li) => li.textContent)).toEqual(run.steps.filter((s) => s.status === 'done' && s.who === 'code').map((s) => `${s.name}. ${s.summary}`))
    expect(within(region()).getByText('The checks read 22 files')).toBeTruthy()
    expect(calls().map((r) => r.textContent)).toEqual(['07:50:01Z engine ran steps 1 to 6 for practice'])
  })

  it('shows no run when a run is on disk and nothing has been called in this exercise: it says nothing has run', () => {
    show([], practiceRun())
    expect(region().querySelector('.happened-todo')!.textContent).toBe('Nothing has run in this exercise yet. The files that are opened and written, and the log of every call, appear here.')
    expect(within(region()).queryByText(/^The run of the checks/)).toBeNull()
    expect(within(region()).queryByText(/^The checks read/)).toBeNull()
    expect(region().querySelector('details')).toBeNull()
    expect(within(region()).queryByRole('list')).toBeNull()
  })

  it('shows no run when a run is on disk and no call of this exercise ran the checks, whatever else was called', () => {
    show([read(1, csv('alerts_check'))], practiceRun())
    expect(listed(/^Opened/)).toEqual([csv('alerts_check')])
    expect(calls()).toHaveLength(1)
    expect(within(region()).queryByText(/^The run of the checks/)).toBeNull()
    expect(within(region()).queryByText(/^The checks read/)).toBeNull()
    expect(region().querySelector('details')).toBeNull()
    cleanup()
    show([read(1, 'runs/practice/run.json'), event(2, 'ran python3 -m premarket cite practice', { actor: 'agent' }), event(3, 'checked the citations for practice: 14 of 14 found', { source: 'engine', actor: 'engine' })], practiceRun())
    expect(calls()).toHaveLength(3)
    expect(region().querySelector('details')).toBeNull()
  })

  it('shows no run for the words of the command on a line that is not the guard\'s: one the app relays from the agents', () => {
    show([typed(1, 'python3 -m premarket run practice', { source: 'agent' })], practiceRun(), 'practice', vi.fn(), 'lead')
    expect(calls().map((r) => r.textContent)).toEqual(['07:50:01Z lead ran python3 -m premarket run practice'])
    expect(within(region()).queryByText(/^The run of the checks/)).toBeNull()
    expect(within(region()).queryByText(/^The checks read/)).toBeNull()
    expect(region().querySelector('details')).toBeNull()
  })

  it('shows no run for a call of the checks that the guard stopped', () => {
    show([stopped(1, 'was blocked from running python3 -m premarket run practice')], practiceRun())   // as the server words a stop
    expect(calls()).toHaveLength(1)
    expect(within(calls()[0]!).getByText('stopped').className).toContain('chip')
    expect(within(region()).queryByText(/^The run of the checks/)).toBeNull()
    expect(within(region()).queryByText(/^The checks read/)).toBeNull()
    expect(region().querySelector('details')).toBeNull()
    cleanup()
    show([typed(1, 'python3 -m premarket run practice', { blocked: true })], practiceRun())
    expect(within(region()).getByText('stopped')).toBeTruthy()
    expect(region().querySelector('details')).toBeNull()
  })

  it('has no run to fold when the checks have not run, however many calls there are', () => {
    show([read(1, csv('alerts_check'))], practiceRun({ run: null }))
    expect(within(region()).queryByText(/^The run of the checks/)).toBeNull()
    expect(within(region()).queryByText(/^The checks read/)).toBeNull()
    cleanup()
    show([read(1, csv('alerts_check'))])
    expect(region().querySelector('details')).toBeNull()
  })
})
