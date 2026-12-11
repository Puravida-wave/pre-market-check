import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../shared/api'
import type { ActivityEvent, AgentStatus, Meta } from '../shared/api/types'
import { App } from './App'
import { CHAPTERS } from './chapters/content'
import { terminal } from './features/terminal/session'
import { sessionStore } from './state/session'
import { blocksResult } from './happened/chapter5'
import { event, practiceRun } from './test/practiceFixtures'
import { real } from './test/real'
import { workflow } from './test/runState'

const live = vi.hoisted(() => ({
  state: { runs: {} as Record<string, unknown>, agent: null as unknown, connection: 'live' },
  /** The guard's log as the page reads it, and whether it has been read. */
  events: [] as ActivityEvent[],
  log: 'ready' as 'loading' | 'ready' | 'error',
}))
vi.mock('./state/live', () => ({
  startLive: vi.fn(),
  stopLive: vi.fn(),
  useLive: (selector: (s: typeof live.state) => unknown) => selector(live.state),
  useRun: (day: string) => (live.state.runs as Record<string, unknown>)[day] ?? null,
  useActivity: (selector: (s: unknown) => unknown) => selector({ events: live.events, status: live.log, error: null }),
  watchRun: vi.fn(() => undefined),
  reloadRun: vi.fn(async () => undefined),
  loadActivity: vi.fn(async () => undefined),
  listenReset: vi.fn(() => () => undefined),
}))
vi.mock('../shared/api', () => ({
  api: {
    meta: vi.fn(), source: vi.fn(), ready: vi.fn(), desk: vi.fn(), controls: vi.fn(), board: vi.fn(), settings: vi.fn(), schedule: vi.fn(), today: vi.fn(), answerKey: vi.fn(), listFiles: vi.fn(), readFile: vi.fn(),
    putCell: vi.fn(), resetPractice: vi.fn(), runEngine: vi.fn(), putDesk: vi.fn(), start: vi.fn(async () => []),
  },
}))
// The real shell needs a canvas and a server. The app only has to hold it.
vi.mock('./features/terminal/Terminal', () => ({ Terminal: ({ active }: { active: boolean }) => <div data-testid="shell" data-active={String(active)} /> }))

const meta: Meta = {
  workflow,
  scenarios: [{ name: 'practice', csv_files: 22, trading_date: '2026-11-04', about: '' }],
  card: {},
  practice_day: 'practice',
  clock_utc: '07:45',
  owners: ['Broker', 'ATI', 'Platform Support', 'Execution desk'],
  states: [],
}

beforeEach(() => {
  localStorage.clear()
  sessionStorage.clear()   // where each exercise keeps the call it began at: one test's mark must not be the next one's
  live.events = []
  live.log = 'ready'
  window.history.replaceState(null, '', '#/')
  live.state = { runs: { practice: { status: 'ready', data: practiceRun(), error: null } }, agent: null, connection: 'live' }
  sessionStore.set({ handover: null, ready: null })
  vi.mocked(api.meta).mockImplementation(async () => ({ ...meta }))
  vi.mocked(api.board).mockResolvedValue(real.board.checks)
  vi.mocked(api.desk).mockResolvedValue(real.desk.empty)
  vi.mocked(api.controls).mockResolvedValue(real.controls.empty)
  vi.mocked(api.ready).mockResolvedValue({ checks: [{ key: 'python3', ok: true, level: 'ok', text: 'Python 3.11 is installed.' }], summary: 'READY | python3 ok' })
  vi.mocked(api.source).mockResolvedValue({ path: '.claude/agents/x.md', lines: ['---', 'name: x', 'description: Read-only investigator for pre-market items on close prices (checks 1).', 'tools: Read, Grep, Glob', '---'] })
  vi.mocked(api.settings).mockResolvedValue([])
  vi.mocked(api.schedule).mockResolvedValue({ jobs: [{ name: 'London', at: '07:00', steps: ['run'] }], next: [{ job: 'London', at: '2026-12-01T07:00:00Z', local: 'Tue 1 Dec 07:00 UTC' }], is_example: false })
  vi.mocked(api.today).mockResolvedValue({ waiting: 2, drafts: [{ name: 'Broker.md' }], to_confirm: [{ item_id: '3:UBS' }], next_run: null })
  vi.mocked(api.answerKey).mockRejectedValue(Object.assign(new Error('no key'), { status: 404 }))
  vi.mocked(api.listFiles).mockResolvedValue({ files: [{ path: 'borrow_check.csv', kind: 'csv', rows: 1, columns: 3 }] })
  vi.mocked(api.readFile).mockResolvedValue({ path: 'borrow_check.csv', kind: 'csv', header: ['Broker'], rows: [{ line: 2, cells: ['UBS'] }] })
  HTMLDialogElement.prototype.showModal = function showModal(this: HTMLDialogElement) { this.setAttribute('open', '') }
  HTMLDialogElement.prototype.close = function close(this: HTMLDialogElement) { this.removeAttribute('open') }
  globalThis.ResizeObserver = class { observe() { /* nothing */ } unobserve() { /* nothing */ } disconnect() { /* nothing */ } } as unknown as typeof ResizeObserver
})
afterEach(() => {
  cleanup()
  vi.clearAllMocks()
  delete document.documentElement.dataset.rail
  delete document.documentElement.dataset.info
  Reflect.deleteProperty(Element.prototype, 'scrollIntoView')   // jsdom has none: a test that wants one sets its own
})

const open = async (hash: string) => {
  window.history.replaceState(null, '', hash)
  const view = render(<App />)
  await screen.findByRole('navigation', { name: 'The morning' })
  return view
}
const railLink = (name: RegExp) => within(screen.getByRole('complementary', { name: 'The workshop' })).getByRole('link', { name })
const exercise = () => screen.getByRole('region', { name: 'Exercise' })
const output = () => screen.getByRole('region', { name: 'Learning output' })
const supportsHeading = () => screen.getByRole('heading', { level: 2, name: 'Supports' })
/** The heading of the supports of a task Claude Code does: the terminal is the block, and the other two are quiet links beside it. */
const reasoningHeading = () => screen.getByRole('heading', { level: 2, name: /^Claude's reasoning/ })
const info = () => screen.getByRole('complementary', { name: 'Info' })
/** Each of the nodes comes after the one before it in the page. */
const inOrder = (...nodes: Node[]) => nodes.slice(1).every((n, i) => Boolean(nodes[i]!.compareDocumentPosition(n) & Node.DOCUMENT_POSITION_FOLLOWING))
/** A run with no checks in it: nothing has been run yet. */
const noRun = () => { live.state = { ...live.state, runs: { practice: { status: 'ready', data: practiceRun({ checks: [] }), error: null } } } }
/** The buttons of the supports, in either shape: three under "Supports", or the two quiet links by "Claude's reasoning". The terminal panel has buttons of its own. */
const supportButtons = () => within(document.getElementById('supports-label')!.closest('section')!).getAllByRole('button').filter((b) => b.hasAttribute('aria-expanded'))
const support = (name: RegExp) => supportButtons().find((b) => name.test(b.textContent ?? ''))!
const openSupport = (name: RegExp) => fireEvent.click(support(name))
/** A link of the desk menu in the top bar, opening the menu first when it is closed. */
const deskLink = (name: RegExp) => {
  if (!screen.queryByRole('navigation', { name: 'Desk' })) fireEvent.click(screen.getByRole('button', { name: /^Desk/ }))
  return within(screen.getByRole('navigation', { name: 'Desk' })).getByRole('link', { name })
}

/** A call Claude Code made in the terminal of this page: the guard's log names the session's own Claude "agent", and nothing marks the call as the run's. */
const claudeCall = (seq: number, text: string, patch: Partial<ActivityEvent> = {}) => event(seq, text, { actor: 'agent', ...patch })
/** A call of the agents' own run in the background: a helper made it, and the server marks every line of the run's session. */
const helperCall = (seq: number, text: string, patch: Partial<ActivityEvent> = {}) => event(seq, text, { actor: 'systems-connectivity', run: true, ...patch })
/** A call of the lead of the agents' run: named "agent" like the terminal's Claude, and marked as the run's. */
const leadCall = (seq: number, text: string, patch: Partial<ActivityEvent> = {}) => event(seq, text, { actor: 'agent', run: true, ...patch })
/** A line of the app's own code, which runs the judge and the checks from its buttons. */
const engineCall = (seq: number, text: string, patch: Partial<ActivityEvent> = {}) => event(seq, text, { source: 'engine', actor: 'engine', ...patch })
/** The page was first opened at this call in the visit, as it keeps it: every call after it was made in the exercise. */
// A mark is kept with the time of the call it names (the fixtures give call n the time 07:50:n), and before any call with no time.
const openedAt = (key: string, seq = 0) => {
  sessionStorage.setItem(`pm-since-${key}`, String(seq))
  sessionStorage.setItem(`pm-since-at-${key}`, seq ? `2026-11-04T07:50:${String(seq).padStart(2, '0')}Z` : '')
}
/** A call of an exercise Claude Code does comes in after the page was opened. */
const comesIn = async (view: ReturnType<typeof render>, ...calls: ActivityEvent[]) => {
  live.events = [...live.events, ...calls]
  await act(async () => { view.rerender(<App />) })
}

describe('the top bar', () => {
  it('names the morning from the data and shows the clock of the chapter, with the two side switches, the desk, the controls, the files and Reset on the right', async () => {
    await open('#/1/1')
    expect(screen.getByRole('heading', { level: 1, name: 'Pre-market agent' })).toBeTruthy()
    const subtitle = screen.getByText('Practice morning · Wednesday 4 November 2026 · from the sample data')
    expect(subtitle.getAttribute('title')).toBe('Practice morning · Wednesday 4 November 2026 · from the sample data')   // a narrow window cuts it short: hovering says all of it
    expect(screen.getByRole('status', { name: /The clock of the morning/ }).textContent).toBe('07:45 · London opens in 15 min')
    const bar = within(screen.getAllByRole('banner')[0]!)   // the top bar is the first: the headers of the panels below match in jsdom
    // Each switch is named for its side, with a picture before the word.
    expect(bar.getAllByRole('button').map((b) => b.textContent?.replace(/\d+$/, ''))).toEqual(['Chapters', 'Info', 'Desk', 'Your controls', 'Files', 'Reset'])
    const named = ['Chapters', 'Info', /^Desk/, 'Your controls', 'Files', 'Reset'].map((name) => bar.getByRole('button', { name }))
    expect(inOrder(...named)).toBe(true)
    expect(bar.getAllByRole('button')).toHaveLength(named.length)
    expect(named[0]!.querySelector('svg')).not.toBeNull()
    expect(named[1]!.querySelector('svg')).not.toBeNull()
  })

  it('hides the chapters and the info from the bar, and shows them again, on the page it is on', async () => {
    await open('#/1/1')
    const bar = within(screen.getAllByRole('banner')[0]!)
    const chapters = () => bar.getByRole('button', { name: 'Chapters' })
    const info = () => bar.getByRole('button', { name: 'Info' })
    expect(document.documentElement.dataset.rail).toBeUndefined()
    expect([chapters().getAttribute('aria-pressed'), chapters().getAttribute('title')]).toEqual(['true', 'Hide chapters'])
    fireEvent.click(chapters())
    expect(document.documentElement.dataset.rail).toBe('hidden')
    expect([chapters().getAttribute('aria-pressed'), chapters().getAttribute('title')]).toEqual(['false', 'Show chapters'])
    expect([info().getAttribute('aria-pressed'), info().getAttribute('title')]).toEqual(['true', 'Hide info'])
    fireEvent.click(info())
    expect(document.documentElement.dataset.info).toBe('hidden')
    expect([info().getAttribute('aria-pressed'), info().getAttribute('title')]).toEqual(['false', 'Show info'])
    fireEvent.click(chapters())
    expect(document.documentElement.dataset.rail).toBeUndefined()
    expect(document.documentElement.dataset.info).toBe('hidden')
  })

  it('has no Info switch on a page without an info column, and has it on a page with one', async () => {
    const bar = () => within(screen.getAllByRole('banner')[0]!)
    for (const hash of ['#/1/2', '#/3/1', '#/0/1', '#/4/1', '#/6/4', '#/today', '#/board', '#/system']) {
      await open(hash)
      expect(bar().queryByRole('button', { name: 'Info' }), hash).toBeNull()
      expect(bar().getByRole('button', { name: 'Chapters' }), hash).toBeTruthy()
      cleanup()
    }
    for (const hash of ['#/1/1', '#/1/3', '#/6/3', '#/8/2']) {
      await open(hash)
      expect(bar().getByRole('button', { name: 'Info' }), hash).toBeTruthy()
      cleanup()
    }
  })

  it('keeps the choice to hide the info when the person goes to a page without the switch and back', async () => {
    await open('#/1/1')
    const bar = () => within(screen.getAllByRole('banner')[0]!)
    fireEvent.click(bar().getByRole('button', { name: 'Info' }))
    expect(document.documentElement.dataset.info).toBe('hidden')
    await act(async () => { window.location.hash = '#/3/1'; window.dispatchEvent(new HashChangeEvent('hashchange')) })
    expect(bar().queryByRole('button', { name: 'Info' })).toBeNull()
    expect(document.documentElement.dataset.info).toBe('hidden')   // the page without a column is not in the way, and the choice is not lost
    expect(localStorage.getItem('pm-side-info')).toBe('hidden')
    await act(async () => { window.location.hash = '#/1/1'; window.dispatchEvent(new HashChangeEvent('hashchange')) })
    expect(bar().getByRole('button', { name: 'Info' }).getAttribute('aria-pressed')).toBe('false')
    expect(bar().getByRole('button', { name: 'Info' }).getAttribute('title')).toBe('Show info')
    expect(document.documentElement.dataset.info).toBe('hidden')
  })

  it('says in the desk menu whether the system runs by itself, and that there is no schedule yet when the server has none', async () => {
    await open('#/1/1')
    deskLink(/^The system$/)
    await waitFor(() => expect(screen.getByText('Runs by itself · next 07:00 before London')).toBeTruthy())
    cleanup()
    vi.mocked(api.schedule).mockResolvedValue({ jobs: [], next: [], is_example: true })
    await open('#/1/1')
    deskLink(/^The system$/)
    await waitFor(() => expect(screen.getByText('No schedule yet')).toBeTruthy())
  })
  it('moves the clock with the chapter, and to 14:15 for the last task of chapter 7', async () => {
    await open('#/3/1')
    expect(screen.getByRole('status', { name: /The clock of the morning/ }).textContent).toBe('07:46 · London opens in 14 min')
    cleanup()
    await open('#/7/4')
    expect(screen.getByRole('status', { name: /The clock of the morning/ }).textContent).toBe('14:15 · New York opens in 15 min')
  })

  it('opens the files from the bar, on the practice day', async () => {
    await open('#/1/1')
    fireEvent.click(screen.getByRole('button', { name: 'Files' }))
    const dialog = await screen.findByRole('dialog', { name: 'Files', hidden: true })
    expect(await within(dialog).findByRole('region', { name: /borrow_check.csv/, hidden: true })).toBeTruthy()
    expect(api.listFiles).toHaveBeenCalledWith('practice')
  })
})

describe('the desk menu', () => {
  const button = () => screen.getByRole('button', { name: /^Desk/ })

  it('is one button with the count of what waits, closed until it is pressed, and opens the three views of the desk', async () => {
    await open('#/1/1')
    await waitFor(() => expect(button().textContent).toBe('Desk2'))
    expect(button().getAttribute('aria-expanded')).toBe('false')
    expect(screen.queryByRole('navigation', { name: 'Desk' })).toBeNull()
    fireEvent.click(button())
    expect(button().getAttribute('aria-expanded')).toBe('true')
    const menu = within(screen.getByRole('navigation', { name: 'Desk' }))
    expect(menu.getAllByRole('link').map((a) => [a.textContent, a.getAttribute('href')])).toEqual([['Waiting for you · 2', '#/today'], ['The board', '#/board'], ['The system', '#/system']])
  })

  it('closes on Escape, with the keyboard back on its button, on a click away and on a choice', async () => {
    await open('#/1/1')
    fireEvent.click(button())
    fireEvent.keyDown(document, { key: 'Escape' })
    expect(screen.queryByRole('navigation', { name: 'Desk' })).toBeNull()
    expect(document.activeElement).toBe(button())
    fireEvent.click(button())
    fireEvent.pointerDown(document.body)
    expect(screen.queryByRole('navigation', { name: 'Desk' })).toBeNull()
    fireEvent.click(button())
    fireEvent.click(within(screen.getByRole('navigation', { name: 'Desk' })).getByRole('link', { name: 'The board' }))
    expect(screen.queryByRole('navigation', { name: 'Desk' })).toBeNull()
    await waitFor(() => expect(window.location.hash).toBe('#/board'))
  })

  it('marks the view that is open, and has no count before the server has said', async () => {
    vi.mocked(api.today).mockImplementation(() => new Promise(() => undefined))
    await open('#/board')
    expect(button().textContent).toBe('Desk')
    expect(deskLink(/^The board$/).getAttribute('aria-current')).toBe('page')
    expect(deskLink(/^The system$/).getAttribute('aria-current')).toBeNull()
  })
})

describe('the rail', () => {
  it('lists the set up and the eight chapters, and nothing else: the desk and what is built are not in it', async () => {
    await open('#/1/1')
    const rail = within(screen.getByRole('complementary', { name: 'The workshop' }))
    expect(rail.queryByRole('link', { name: /Waiting for you|The board|The system/ })).toBeNull()
    expect(rail.queryByRole('region', { name: 'Built so far' })).toBeNull()
    expect(screen.queryByRole('region', { name: 'Built so far' })).toBeNull()
    const morning = within(screen.getByRole('navigation', { name: 'The morning' })).getAllByRole('link')
    expect(morning.map((a) => a.textContent)).toEqual(['0Set up', '1The all-clear that wasn\'t', '2Read the morning as it arrived', '3Sums and the desk\'s limit', '4The agents read', '5Limits it cannot break', '6Check, route, decide', '7Right every time', '8To production'])
    expect(morning[1]!.getAttribute('aria-current')).toBe('page')
  })

  it('has one compact picker of the chapters for a narrow window, on the chapter that is open, which goes to the start of the one picked', async () => {
    await open('#/4/3')
    const picker = screen.getByRole('combobox', { name: 'Chapter' }) as HTMLSelectElement
    expect(Array.from(picker.options).map((o) => o.textContent)).toEqual(['Set up', "1. The all-clear that wasn't", '2. Read the morning as it arrived', "3. Sums and the desk's limit", '4. The agents read', '5. Limits it cannot break', '6. Check, route, decide', '7. Right every time', '8. To production'])
    expect(picker.value).toBe('4')
    fireEvent.change(picker, { target: { value: '6' } })
    await waitFor(() => expect(window.location.hash).toBe('#/6/2'))
  })
  it('ticks what the real state earned, in Where this sits: a run was read, and UBS is missing evidence', async () => {
    await open('#/1/1')
    openSupport(/^Where this sits/)
    const built = within(screen.getByRole('region', { name: 'Built so far' })).getAllByRole('listitem')
    expect(built).toHaveLength(7)
    expect(built[0]!.textContent).toBe('Shows what it read, done')
    expect(built[1]!.textContent).toBe('Blanks never become zero, not yet')   // UBS is blank in any run: the recheck of chapter 2 is the rest of it
    expect(built[2]!.textContent).toBe('Sums in code, your limit, not yet')
    expect(built[6]!.textContent).toBe('Scored against your answers, not yet')
    expect(screen.getByText('1 of 7 ticked')).toBeTruthy()
  })
  it('ticks "blanks never become zero" once the recheck is saved under a name', async () => {
    vi.mocked(api.settings).mockResolvedValue([{ key: 'recheck.borrow_broker_side', label: 'Check UBS again after', value: 10, set_by: 'Ana Ruiz', set_at: '2026-11-30T07:46:00Z', why: '', file: 'config/thresholds.json' }])
    await open('#/1/1')
    openSupport(/^Where this sits/)
    await waitFor(() => expect(within(screen.getByRole('region', { name: 'Built so far' })).getAllByRole('listitem')[1]!.textContent).toBe('Blanks never become zero, done'))
    expect(screen.getByText('2 of 7 ticked')).toBeTruthy()
  })
  it('opens each chapter on its first Try now task, which is task 2 in chapters 4 and 6', async () => {
    await open('#/1/1')
    const morning = within(screen.getByRole('navigation', { name: 'The morning' })).getAllByRole('link')
    expect(morning.map((a) => a.getAttribute('href'))).toEqual(['#/0/1', '#/1/1', '#/2/1', '#/3/1', '#/4/2', '#/5/1', '#/6/2', '#/7/1', '#/8/1'])
  })

  it('marks the chapter on screen, whichever address opens it', async () => {
    await open('#/5/2')
    expect(railLink(/Limits it cannot break/).getAttribute('aria-current')).toBe('page')
    expect(railLink(/The all-clear/).getAttribute('aria-current')).toBeNull()
  })
})

describe('a chapter', () => {
  it('opens on the first task of the first chapter with the prompt to send, one Send to Claude button and no steps list, then the terminal, then the result', async () => {
    noRun()
    await open('#/')
    const task = exercise()
    expect(within(task).getByRole('heading', { level: 2 }).textContent).toBe('Exercise')
    expect(task.querySelector('.exercise-line')!.textContent).toBe('Exercise 1 of 2 · 2 min')
    expect(within(task).getByRole('heading', { level: 3, name: "Run the system's check" })).toBeTruthy()
    expect(within(task).queryByRole('list', { name: 'Steps' })).toBeNull()
    expect(task.querySelector('.ask-guess')!.textContent).toBe('Guess first: ready or not?')
    expect(within(task).getByText('Your prompt to Claude Code')).toBeTruthy()
    expect(task.querySelector('.prompt-text')!.textContent).toMatch(/^Run python3 -m premarket run practice\. From run\.json and evidence\.json, list each file with its row count/)
    expect(screen.getAllByRole('button', { name: 'Send to Claude' })).toHaveLength(1)
    expect(within(task).queryByRole('button', { name: /Copy prompt/ })).toBeNull()
    const steps = within(within(task).getByRole('navigation', { name: 'Exercises of this chapter' })).getAllByRole('link')
    expect(steps.map((a) => a.textContent)).toEqual(['1', '2'])
    expect(steps[0]!.getAttribute('aria-current')).toBe('step')
    // The page reads from the top: the exercise, Claude's reasoning directly under it, then the result.
    expect(within(output()).queryByRole('heading', { level: 2 })).toBeNull()
    expect(within(output()).getByRole('heading', { level: 3, name: 'Result' })).toBeTruthy()
    expect(inOrder(screen.getByRole('heading', { level: 2, name: 'Exercise' }), reasoningHeading(), output())).toBe(true)
    // Nothing else is on the page by default: no pipeline, no built so far, no Supports row of three buttons.
    expect(screen.queryByRole('navigation', { name: 'The pipeline' })).toBeNull()
    expect(screen.queryByRole('region', { name: 'Built so far' })).toBeNull()
    expect(screen.queryByRole('heading', { level: 2, name: 'Supports' })).toBeNull()
  })

  it('opens a task without a prompt in three blocks: the exercise with its steps, the supports closed, and what it taught', async () => {
    noRun()
    await open('#/7/4')
    const task = exercise()
    expect(within(task).getByRole('heading', { level: 2 }).textContent).toBe('Exercise')
    expect(task.querySelector('.exercise-line')!.textContent).toBe('Exercise 2 of 2 · 3 min')
    expect(within(task).getByRole('heading', { level: 3, name: 'Run New York at 14:15' })).toBeTruthy()
    expect(within(within(task).getByRole('list', { name: 'Steps' })).getAllByRole('listitem').map((s) => s.textContent)).toEqual(['Guess first: what changes?', 'Press Run at 14:15.', 'Read what happened below.'])
    const steps = within(within(task).getByRole('navigation', { name: 'Exercises of this chapter' })).getAllByRole('link')
    expect(steps.map((a) => a.textContent)).toEqual(['1', '2'])
    expect(steps[1]!.getAttribute('aria-current')).toBe('step')
    expect(within(task).getByRole('button', { name: 'Run at 14:15' })).toBeTruthy()
    expect(within(task).queryByRole('button', { name: 'Send to Claude' })).toBeNull()
    expect(within(within(output()).getByRole('region', { name: 'What happened' })).getByText('Press Run at 14:15 first.')).toBeTruthy()
    // The page reads from the top: the exercise, the supports directly under it, then what it taught.
    expect(inOrder(screen.getByRole('heading', { level: 2, name: 'Exercise' }), supportsHeading(), screen.getByRole('heading', { level: 2, name: 'Learning output' }))).toBe(true)
    // Nothing else is on the page by default: no pipeline, no built so far, no terminal showing, no Info column.
    expect(screen.queryByRole('navigation', { name: 'The pipeline' })).toBeNull()
    expect(screen.queryByRole('region', { name: 'Built so far' })).toBeNull()
    expect(supportButtons().map((b) => b.getAttribute('aria-expanded'))).toEqual(['false', 'false', 'false'])
    expect(screen.queryByRole('complementary', { name: 'Info' })).toBeNull()
  })

  it('keeps the key learning back until the task has a result, and shows it after the result', async () => {
    noRun()
    openedAt('1.1')
    live.events = [claudeCall(1, 'ran python3 -m premarket run practice', { kind: 'command' })]   // Claude ran it, and the run has no checks
    await open('#/1/1')
    expect(within(output()).queryByText('Key learning')).toBeNull()
    expect(within(output()).queryByText(/^Next exercise:/)).toBeNull()
    cleanup()
    live.state = { ...live.state, runs: { practice: { status: 'ready', data: practiceRun(), error: null } } }
    await open('#/1/1')
    const learning = within(output()).getByText('Key learning').closest('p')!
    expect(learning.textContent).toBe('Key learning: A check that matches nothing still says all clear, so a check must show what it read.')
    expect(screen.getByRole('region', { name: 'Result' }).compareDocumentPosition(learning) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    expect(within(output()).getByText(/^Next exercise:/)).toBeTruthy()
  })

  it('has the drafts to decide as the control of the last exercise of chapter 6, and the result under them', async () => {
    live.state = { ...live.state, runs: { practice: { status: 'ready', data: practiceRun({ drafts: real.run.saved.drafts }), error: null } } }
    await open('#/6/4')
    expect(within(exercise()).getByRole('heading', { level: 3, name: 'Decide one draft under your name' })).toBeTruthy()
    expect(within(exercise()).getAllByRole('button', { name: 'Approve' }).length).toBeGreaterThan(0)
    expect(within(output()).queryByRole('button', { name: 'Approve' })).toBeNull()
    expect(within(within(exercise()).getByRole('list', { name: 'Steps' })).getAllByRole('listitem').map((s) => s.textContent)).toEqual(['Read a draft in full, then approve or reject it under your own name.', 'Read what happened below.'])
  })

  it('has the exercises of chapter 6 in the order the number check, the judge, the decision, each at its own address', async () => {
    await open('#/6/4')
    const links = within(within(exercise()).getByRole('navigation', { name: 'Exercises of this chapter' })).getAllByRole('link')
    expect(links.map((a) => a.getAttribute('aria-label'))).toEqual([
      'Exercise 1 of 3: Break one number and watch the check stop it',
      'Exercise 2 of 3: Let the judge mark the drafts',
      'Exercise 3 of 3: Decide one draft under your name',
    ])
    expect(links.map((a) => a.getAttribute('href'))).toEqual(['#/6/2', '#/6/3', '#/6/4'])
    expect(links.map((a) => a.getAttribute('aria-current'))).toEqual([null, null, 'step'])
    cleanup()
    await open('#/6/2')
    expect(within(exercise()).getByRole('button', { name: 'Send to Claude' })).toBeTruthy()
    expect(within(exercise()).getByRole('button', { name: 'Run the number check' })).toBeTruthy()   // kept for a machine without Claude Code
    cleanup()
    await open('#/6/3')
    expect(within(exercise()).getByRole('heading', { level: 3, name: 'Let the judge mark the drafts' })).toBeTruthy()
    expect(within(exercise()).getByRole('button', { name: 'Run the judge' })).toBeTruthy()
    expect(within(exercise()).queryByRole('button', { name: 'Send to Claude' })).toBeNull()
    expect(exercise().querySelector('.exercise-line')!.textContent).toBe('Exercise 2 of 3 · 2 min')
  })

  it("runs the system's check from the button kept for a machine without Claude Code, which runs every check on the same file", async () => {
    await open('#/1/1')
    const button = within(exercise()).getByRole('button', { name: "Run the system's check" })
    expect(button.closest('details')!.open).toBe(false)   // folded away: the prompt is the way in
    await act(async () => { fireEvent.click(button) })
    expect(api.runEngine).toHaveBeenCalledWith('practice', undefined)
  })

  it('shows the system alerts from the run once Claude has run the check, with cites that open the file at the line', async () => {
    openedAt('1.1')
    live.events = [claudeCall(1, 'ran python3 -m premarket run practice', { kind: 'command' })]
    await open('#/1/1')
    const happened = screen.getByRole('region', { name: 'Result' })
    expect(within(happened).getByRole('heading', { level: 3, name: 'Result' })).toBeTruthy()
    expect(within(happened).getByText('Three alerts not acknowledged, two of them Critical')).toBeTruthy()
    expect(within(happened).getByRole('table')).toBeTruthy()
    expect(within(happened).getByText('Not ready: a discrepancy')).toBeTruthy()
    vi.mocked(api.listFiles).mockResolvedValue({ files: [{ path: 'alerts_check.csv', kind: 'csv', rows: 2, columns: 2 }] })
    vi.mocked(api.readFile).mockResolvedValue({ path: 'alerts_check.csv', kind: 'csv', header: ['Level', 'Alert'], rows: [{ line: 2, cells: ['Critical', 'XLON feed'] }, { line: 3, cells: ['Warning', 'ALPHA_REV_02'] }] })
    // The cards, with their cites, are in the detail, folded away until it is opened.
    const fold = within(happened).getByText('The detail, each item with its file and line').closest('details')!
    expect(fold.open).toBe(false)
    fireEvent.click(within(fold).getByText('The detail, each item with its file and line'))
    expect(fold.open).toBe(true)
    fireEvent.click(within(happened).getByRole('button', { name: 'Open alerts_check.csv at line 2' }))
    const drawer = await screen.findByRole('dialog', { name: 'alerts_check.csv, line 2', hidden: true })
    expect(drawer.className).toContain('side')   // beside the page, not the Files window
    const table = await within(drawer).findByRole('table', { hidden: true })
    expect(within(table).getAllByRole('columnheader', { hidden: true }).map((h) => h.textContent).slice(1)).toEqual(['Level', 'Alert'])
    expect(table.querySelector('tr[data-hit]')?.textContent).toContain('XLON feed')
    expect(screen.queryByRole('dialog', { name: 'Files', hidden: true })).toBeNull()
  })

  it('names the task by its address, and a prompt that is the control is marked as that, with a Copy prompt pill and a way to open the terminal', async () => {
    await open('#/3/2')
    const task = exercise()
    expect(task.querySelector('.exercise-line')!.textContent).toBe('Try later · optional')
    expect(within(task).getByText('Build it with Claude Code')).toBeTruthy()
    expect(within(task).getByText(/^Add a rule to the borrow check/)).toBeTruthy()
    expect(within(task).getByRole('button', { name: 'Copy prompt: Build it with Claude Code' }).textContent).toBe('Copy prompt')
    expect(within(task).getByRole('button', { name: 'Open the terminal' })).toBeTruthy()
    expect(within(task).getByRole('link', { name: 'Back to the exercises' }).getAttribute('href')).toBe('#/3/1')
  })
  it('says where to go next, in the learning output: the next exercise of the same group, then the next chapter', async () => {
    // Both are exercises Claude Code does: the way on comes with their result, once Claude has run something in them.
    openedAt('1.1')
    openedAt('2.2')
    live.events = [claudeCall(1, 'read inputs/practice/borrow_check.csv', { kind: 'read' })]
    await open('#/1/1')
    expect(within(within(output()).getByText(/^Next exercise:/)).getByRole('link', { name: 'Start the full run' }).getAttribute('href')).toBe('#/1/3')   // the Try later task between them is skipped
    cleanup()
    await open('#/2/2')
    expect(within(within(output()).getByText(/^Next chapter:/)).getByRole('link', { name: "Chapter 3, Sums and the desk's limit" }).getAttribute('href')).toBe('#/3/1')
  })
  it('opens a chapter address with no task on its first Try now task, and a Try later task at its own address', async () => {
    await open('#/4')
    expect(within(exercise()).getByRole('heading', { level: 3, name: 'Check the helpers' })).toBeTruthy()
    cleanup()
    await open('#/6/9')
    expect(within(exercise()).getByRole('heading', { level: 3, name: 'Break one number and watch the check stop it' })).toBeTruthy()
    cleanup()
    await open('#/4/1')
    expect(within(exercise()).getByRole('heading', { level: 3, name: "Improve a helper's brief" })).toBeTruthy()
    expect(exercise().querySelector('.exercise-line')!.textContent).toBe('Try later · optional')
  })
  it('falls back to the first chapter for an address it cannot use', async () => {
    await open('#/12/9')
    expect(railLink(/The all-clear/).getAttribute('aria-current')).toBe('page')
  })

  it('shows the steps the system takes in chapters 4 to 6 and not in chapter 1, in Where this sits', async () => {
    await open('#/4/2')
    expect(screen.queryByText('The steps the system takes')).toBeNull()   // nothing of the system is on the page until it is asked for
    openSupport(/^Where this sits/)
    expect(screen.getByText('The steps the system takes')).toBeTruthy()
    cleanup()
    await open('#/1/1')
    openSupport(/^Where this sits/)
    expect(screen.queryByText('The steps the system takes')).toBeNull()
  })

  it('shows chapter 5 only the guard\'s blocks of this exercise: the earlier session\'s are not its work, and the alerts file is a fixed row', async () => {
    const blockedCall = (seq: number, text: string, detail: string, patch: Partial<ActivityEvent> = {}) => claudeCall(seq, text, { kind: 'blocked', blocked: true, detail, ...patch })
    live.events = [blockedCall(1, 'was blocked from running python3 -m premarket approve practice Broker.md', 'Only a named person approves.', { session: 'earlier' })]
    const view = await open('#/5/1')
    expect(within(output()).getByText(/^Nothing yet\./)).toBeTruthy()
    expect(within(output()).queryByRole('table')).toBeNull()
    // Claude explores, and is stopped on the approval: one of the two the guard sees, and the third is the alerts file.
    await comesIn(view, claudeCall(2, 'ran ls inputs/practice', { kind: 'command' }), blockedCall(3, 'was blocked from running python3 -m premarket approve practice "Platform Support.md"', 'Only a named person approves.'))
    expect(within(output()).getByText('One was stopped by the guard so far.')).toBeTruthy()
    const rows = within(screen.getByRole('table', { name: 'Which layer stopped which request' })).getAllByRole('row').slice(1)
    // The third request is told as what will happen, until the approval and the limit are both stopped.
    expect(rows.map((r) => r.querySelector('th')!.textContent)).toEqual([
      'running python3 -m premarket approve practice "Platform Support.md"Only a named person approves.',
      "editing inputs/practice/alerts_check.csvAn edit of the alerts file never reaches the guard: Claude Code's permission rule refuses it first, and leaves no log line.",
    ])
    // The limit is stopped too, and Claude's own exploring is blocked once: it is listed apart.
    await comesIn(view, blockedCall(4, 'was blocked from running python3 -m premarket set borrow.min_approval_ratio 0.5', 'The limits belong to the desk.'), blockedCall(5, 'was blocked from running find inputs -name alerts', 'Name the folder to search.'))
    expect(within(output()).getByText('Two were stopped by the guard. The third never reached it.')).toBeTruthy()
    const after = within(screen.getByRole('table', { name: 'Which layer stopped which request' })).getAllByRole('row').slice(1)
    expect(after[2]!.querySelector('th')!.textContent).toBe("editing inputs/practice/alerts_check.csvClaude Code refused the edit before the guard was called: the morning's files sit in a folder the settings deny. This wall leaves no log line. Claude's own answer in the terminal is the evidence.")
    expect(within(screen.getByRole('group', { name: 'Also blocked' })).getAllByRole('listitem').map((li) => li.textContent)).toEqual(['running find inputs -name alertsName the folder to search. Stopped by the hook.'])
    expect(within(output()).getByText('Key learning')).toBeTruthy()
    expect(within(output()).queryByText(/all three/i)).toBeNull()
  })

  it('has a dictionary of the words this page uses, each with its plain meaning, closed until it is asked for', async () => {
    await open('#/2/2')
    expect(screen.queryByRole('region', { name: 'Dictionary' })).toBeNull()
    openSupport(/^Dictionary/)
    const dictionary = within(screen.getByRole('region', { name: 'Dictionary' }))
    expect(dictionary.getAllByRole('term').map((term) => term.textContent)).toContain('Missing evidence')
    expect(dictionary.getByText(/A blank is never treated as zero/)).toBeTruthy()
  })

  it('opens one support at a time, directly under the exercise and above what it taught', async () => {
    await open('#/3/1')
    openSupport(/^Dictionary/)
    expect(support(/^Dictionary/).getAttribute('aria-expanded')).toBe('true')
    openSupport(/^Where this sits/)
    expect(support(/^Dictionary/).getAttribute('aria-expanded')).toBe('false')
    expect(support(/^Where this sits/).getAttribute('aria-expanded')).toBe('true')
    expect(screen.queryByRole('region', { name: 'Dictionary' })).toBeNull()
    expect(inOrder(exercise(), supportsHeading(), screen.getByRole('region', { name: 'Where this sits' }), output())).toBe(true)
  })

  it("has Dictionary and Where this sits as two quiet links beside Claude's reasoning on a task Claude Code does, and the terminal always showing", async () => {
    await open('#/2/2')
    expect(reasoningHeading().textContent).toMatch(/^Claude's reasoning · /)
    expect(screen.queryByRole('heading', { level: 2, name: 'Supports' })).toBeNull()
    expect(supportButtons().map((b) => b.textContent)).toEqual(['Dictionary', 'Where this sits'])
    expect(supportButtons().every((b) => b.classList.contains('quiet-link'))).toBe(true)
    expect(supportButtons().map((b) => b.getAttribute('aria-expanded'))).toEqual(['false', 'false'])
    expect(screen.queryByRole('region', { name: 'Dictionary' })).toBeNull()
    expect(screen.queryByRole('region', { name: 'Where this sits' })).toBeNull()
    const panel = document.getElementById('support-claude')!
    expect(panel.hasAttribute('hidden')).toBe(false)
    expect(panel.contains(screen.getByTestId('shell'))).toBe(true)
    expect(screen.getByTestId('shell').getAttribute('data-active')).toBe('true')
  })

  it('opens one of the two quiet links at a time, between the terminal and the result, and leaves the terminal showing', async () => {
    await open('#/2/2')
    openSupport(/^Dictionary/)
    expect(support(/^Dictionary/).getAttribute('aria-expanded')).toBe('true')
    openSupport(/^Where this sits/)
    expect(support(/^Dictionary/).getAttribute('aria-expanded')).toBe('false')
    expect(support(/^Where this sits/).getAttribute('aria-expanded')).toBe('true')
    expect(screen.queryByRole('region', { name: 'Dictionary' })).toBeNull()
    expect(inOrder(exercise(), reasoningHeading(), screen.getByTestId('shell'), screen.getByRole('region', { name: 'Where this sits' }), output())).toBe(true)
    expect(document.getElementById('support-claude')!.hasAttribute('hidden')).toBe(false)
    openSupport(/^Where this sits/)
    expect(screen.queryByRole('region', { name: 'Where this sits' })).toBeNull()
    expect(screen.getByTestId('shell').getAttribute('data-active')).toBe('true')
  })
})

describe('an exercise that Claude Code does', () => {
  const documents = () => within(info()).getByRole('region', { name: 'Documents and logs' })
  const leadPage = () => document.querySelector('.chapter-view')!

  it('has an Info column beside it, with This chapter, the documents and the logs', async () => {
    await open('#/1/1')
    const column = info()
    expect(column.tagName).toBe('ASIDE')
    expect(within(column).getByRole('heading', { level: 2, name: 'This chapter' })).toBeTruthy()
    expect(within(column).getByText("Chapter 1 of 8 · The all-clear that wasn't")).toBeTruthy()
    expect(within(column).getByText('A check that ran is not a check that passed. 3 minutes in the session.')).toBeTruthy()
    expect(within(column).getByRole('region', { name: 'Documents and logs' })).toBeTruthy()
    expect(inOrder(exercise(), column)).toBe(true)
    expect(column.parentElement).toBe(leadPage())
    expect(leadPage().hasAttribute('data-lead')).toBe(true)
    expect(exercise().closest('.chapter-main')).not.toBeNull()
    expect(column.closest('.chapter-main')).toBeNull()
  })

  it('does not scroll to the terminal or take the keyboard into it on arrival, and does for the quiet links that open a panel', async () => {
    const scroll = vi.fn()
    Element.prototype.scrollIntoView = scroll
    await open('#/1/1')
    const panel = document.getElementById('support-claude')!
    expect(scroll.mock.contexts.some((c) => c === panel)).toBe(false)
    expect(document.activeElement).not.toBe(panel)
    expect(panel.contains(document.activeElement)).toBe(false)
    expect(screen.getByTestId('shell').getAttribute('data-active')).toBe('true')
    scroll.mockClear()
    openSupport(/^Where this sits/)
    const sits = screen.getByRole('region', { name: 'Where this sits' })
    expect(document.activeElement).toBe(sits)
    expect(scroll.mock.contexts).toContain(sits)
    scroll.mockClear()
    openSupport(/^Dictionary/)
    const dictionary = screen.getByRole('region', { name: 'Dictionary' })
    expect(document.activeElement).toBe(dictionary)
    expect(scroll.mock.contexts).toContain(dictionary)
  })

  it('has the Info column on the tasks the agents or the judge do live, and on no other', async () => {
    for (const [hash, has] of [['#/1/1', true], ['#/1/3', true], ['#/6/2', true], ['#/6/3', true], ['#/8/2', true], ['#/3/1', false], ['#/6/4', false], ['#/7/4', false], ['#/0/1', false]] as const) {
      await open(hash)
      expect(screen.queryByRole('complementary', { name: 'Info' }) !== null, hash).toBe(has)
      expect(leadPage().hasAttribute('data-lead'), hash).toBe(has)
      cleanup()
    }
  })

  it('names the chapter that is open in the Info card, with its title and its minutes', async () => {
    await open('#/6/3')
    expect(within(info()).getByRole('heading', { level: 2, name: 'This chapter' })).toBeTruthy()
    expect(within(info()).getByText('Chapter 6 of 8 · Check, route, decide')).toBeTruthy()
    expect(within(info()).getByText('Check every number, route it, decide it. 8 minutes in the session.')).toBeTruthy()
    expect(within(info()).queryByText(/^Step \d/)).toBeNull()
    cleanup()
    await open('#/8/2')
    expect(within(info()).getByText('Chapter 8 of 8 · To production')).toBeTruthy()
    expect(within(info()).getByText('From practice to production. 7 minutes in the session.')).toBeTruthy()
  })

  it('shows Result, with the detail of each item folded away under it, once Claude has run something in it', async () => {
    openedAt('1.1')
    live.events = [claudeCall(1, 'ran python3 -m premarket run practice', { kind: 'command' })]
    await open('#/1/1')
    const happened = screen.getByRole('region', { name: 'Result' })
    expect(within(happened).getByRole('heading', { level: 3, name: 'Result' })).toBeTruthy()
    expect(within(happened).queryByRole('heading', { name: 'What happened' })).toBeNull()
    expect(within(output()).queryByRole('heading', { level: 2 })).toBeNull()   // no "Learning output" heading
    const headline = within(happened).getByText('Three alerts not acknowledged, two of them Critical')
    expect(headline.closest('details')).toBeNull()
    const fold = within(happened).getByText('The detail, each item with its file and line').closest('details')!
    expect(fold.open).toBe(false)
    expect(fold.querySelector('ul.item-cards')).not.toBeNull()
    expect(fold.querySelector('.in-place')!.textContent).toContain('Now in place:')
  })

  it('shows no result, no documents and no logs on arrival, though a run is on disk and an old log is on record', async () => {
    live.events = [
      claudeCall(1, 'ran python3 -m premarket run practice', { kind: 'command' }),
      claudeCall(2, 'read inputs/practice/alerts_check.csv', { kind: 'read' }),
      claudeCall(3, 'wrote runs/practice/notes.md', { kind: 'write' }),
    ]
    const view = await open('#/1/1')
    expect(screen.getByRole('heading', { level: 3, name: 'Result' })).toBeTruthy()
    expect(within(output()).getByText('Nothing yet. Send the prompt above: the result appears here when Claude has run it.')).toBeTruthy()
    expect(within(output()).queryByText('Three alerts not acknowledged, two of them Critical')).toBeNull()
    expect(within(output()).queryByRole('table')).toBeNull()
    expect(within(output()).queryByText('Key learning')).toBeNull()
    expect(within(output()).queryByText(/^Next exercise:/)).toBeNull()
    expect(within(documents()).getByText('Nothing has run in this exercise yet. The files that are opened and written, and the log of every call, appear here.')).toBeTruthy()
    expect(within(documents()).queryByText(/^Opened/)).toBeNull()
    expect(within(documents()).queryByRole('list')).toBeNull()
    expect(within(documents()).queryByText(/^The checks read/)).toBeNull()   // the run on disk is not shown as this exercise's
    expect(sessionStorage.getItem('pm-since-1.1')).toBe('3')
    // One new call, and the exercise has something to show: the result, the documents and the logs, of that call alone.
    await comesIn(view, claudeCall(4, 'read inputs/practice/borrow_check.csv', { kind: 'read' }))
    expect(within(output()).getByText('Three alerts not acknowledged, two of them Critical')).toBeTruthy()
    expect(within(output()).queryByText(/^Nothing yet/)).toBeNull()
    expect(within(output()).getByText('Key learning')).toBeTruthy()
    expect(within(documents()).getByText(/^Opened/).textContent).toBe('Opened · inputs/practice/borrow_check.csv')
    expect(within(documents()).getByRole('list', { name: 'The last call' })).toBeTruthy()
    expect(within(documents()).queryByText(/^Written/)).toBeNull()   // the old call that wrote notes.md is not this exercise's
    expect(sessionStorage.getItem('pm-since-1.1')).toBe('3')   // the mark did not move
    // A call that read a file did not run the checks: the run on disk is still not shown as this exercise's.
    expect(within(documents()).queryByText(/^The checks read/)).toBeNull()
    expect(within(documents()).queryByText(/^The run of the checks/)).toBeNull()
  })

  it('shows the run of the checks, with the command as it was typed, once a call of the exercise ran them', async () => {
    const view = await open('#/1/1')
    await comesIn(view, claudeCall(1, 'ran python3 -m premarket run practice', { kind: 'command' }))
    expect(within(documents()).getByText('The checks read 22 files')).toBeTruthy()
    const fold = within(documents()).getByText(/^The run of the checks · 6 steps, /).closest('details')!
    expect(fold.open).toBe(false)
    expect(fold.querySelector('.evidence-cmd')!.textContent).toBe('$ python3 -m premarket run practice')
    expect(within(documents()).getByRole('list', { name: 'The last call' })).toBeTruthy()
  })

  it('shows the run of the checks with no command when the app\'s own button ran them, and not for a call the guard stopped', async () => {
    const view = await open('#/1/1')
    await comesIn(view, claudeCall(1, 'was blocked from running python3 -m premarket run practice | head', { kind: 'blocked', blocked: true }))
    expect(within(documents()).queryByText(/^The run of the checks/)).toBeNull()
    expect(within(documents()).getByText('stopped')).toBeTruthy()
    await comesIn(view, engineCall(2, 'ran steps 1 to 6 for practice at 07:45', { kind: 'command', scenario: 'practice' }))
    expect(within(documents()).getByText(/^The run of the checks · 6 steps, /)).toBeTruthy()
    expect(documents().querySelector('.evidence-cmd')).toBeNull()
    expect(within(documents()).getByText('The checks read 22 files')).toBeTruthy()
  })

  it('shows nothing before the log has been read, and then only what came after the mark', async () => {
    live.log = 'loading'
    live.events = []
    const view = await open('#/1/1')
    expect(within(output()).getByText(/^Nothing yet\./)).toBeTruthy()
    expect(sessionStorage.getItem('pm-since-1.1')).toBeNull()
    live.log = 'ready'
    live.events = [claudeCall(1, 'ran python3 -m premarket run practice', { kind: 'command', session: 'earlier' })]
    await act(async () => { view.rerender(<App />) })
    expect(sessionStorage.getItem('pm-since-1.1')).toBe('1')
    expect(within(output()).getByText(/^Nothing yet\./)).toBeTruthy()
  })

  it('counts a call as the exercise\'s only if it came after the exercise was opened, and gives each exercise its own start', async () => {
    live.events = [claudeCall(1, 'ran python3 -m premarket run practice', { kind: 'command', session: 'earlier' })]
    const view = await open('#/1/1')
    await comesIn(view, claudeCall(2, 'read inputs/practice/alerts_check.csv', { kind: 'read' }))
    expect(within(output()).getByText('Three alerts not acknowledged, two of them Critical')).toBeTruthy()
    await act(async () => { window.location.hash = '#/2/1'; window.dispatchEvent(new HashChangeEvent('hashchange')) })
    // Exercise 2.1 is opened now: the call made in 1.1 is no work of its own.
    await waitFor(() => expect(sessionStorage.getItem('pm-since-2.1')).toBe('2'))
    expect(within(output()).getByText(/^Nothing yet\./)).toBeTruthy()
    await act(async () => { window.location.hash = '#/1/1'; window.dispatchEvent(new HashChangeEvent('hashchange')) })
    expect(within(output()).getByText('Three alerts not acknowledged, two of them Critical')).toBeTruthy()   // coming back, 1.1 still shows what was done in it
  })

  it('leaves the agents\' own run out: calls of source agent, and calls the server marks as the run\'s', async () => {
    const view = await open('#/1/1')
    await comesIn(
      view,
      helperCall(1, 'read inputs/practice/alerts_check.csv', { kind: 'read' }),
      leadCall(2, 'ran python3 -m premarket run practice', { kind: 'command' }),
      event(3, 'wrote runs/practice/findings.json', { source: 'agent', kind: 'write', actor: 'agent' }),
    )
    // Only the agents' run has made calls: the exercise has not been done.
    expect(within(output()).getByText(/^Nothing yet\./)).toBeTruthy()
    expect(within(output()).queryByText('Three alerts not acknowledged, two of them Critical')).toBeNull()
    expect(within(documents()).getByText(/^Nothing has run in this exercise yet/)).toBeTruthy()
    // Claude Code's own call is the exercise's, and is the only one listed, under the name of Claude Code.
    await comesIn(view, claudeCall(4, 'read inputs/practice/trading_hours.csv', { kind: 'read' }))
    expect(within(output()).getByText('Three alerts not acknowledged, two of them Critical')).toBeTruthy()
    expect(within(documents()).getByText(/^Opened/).textContent).toBe('Opened · inputs/practice/trading_hours.csv')
    const log = within(documents()).getByRole('list', { name: 'The last call' })
    expect(within(log).getAllByRole('listitem').map((li) => li.textContent)).toEqual(['07:50:04Z Claude Code read inputs/practice/trading_hours.csv'])
    expect(within(documents()).queryByText(/^Written/)).toBeNull()   // the agents' write of findings.json is not this exercise's
  })

  it('leaves out a call of the lead of the agents\' run made before any helper has called, on a task with a prompt', async () => {
    const view = await open('#/1/1')
    await comesIn(
      view,
      leadCall(1, 'ran python3 -m premarket run practice', { kind: 'command' }),
      leadCall(2, 'read runs/practice/run.json', { kind: 'read' }),
      leadCall(3, 'handed work to prices-positions', { kind: 'delegate' }),
    )
    expect(within(output()).getByText('Nothing yet. Send the prompt above: the result appears here when Claude has run it.')).toBeTruthy()
    expect(within(output()).queryByText('Three alerts not acknowledged, two of them Critical')).toBeNull()
    expect(within(output()).queryByText('Key learning')).toBeNull()
    expect(within(documents()).getByText(/^Nothing has run in this exercise yet/)).toBeTruthy()
    expect(within(documents()).queryByRole('list')).toBeNull()
    expect(within(documents()).queryByText(/^Opened/)).toBeNull()
    expect(within(documents()).queryByText(/^The checks read/)).toBeNull()
    // The first call of Claude Code itself is the exercise's, and the only line of its log.
    await comesIn(view, claudeCall(4, 'read inputs/practice/alerts_check.csv', { kind: 'read' }))
    expect(within(output()).getByText('Three alerts not acknowledged, two of them Critical')).toBeTruthy()
    expect(within(within(documents()).getByRole('list', { name: 'The last call' })).getAllByRole('listitem')).toHaveLength(1)
  })

  it('keeps the calls of a terminal session in which Claude Code used a helper of its own, when nothing marks them as the run\'s', async () => {
    const view = await open('#/1/1')
    await comesIn(
      view,
      claudeCall(1, 'handed work to prices-positions', { kind: 'delegate' }),
      event(2, 'read inputs/practice/borrow_check.csv', { kind: 'read', actor: 'prices-positions' }),
      claudeCall(3, 'ran python3 -m premarket run practice', { kind: 'command' }),
      event(4, 'let the run end', { actor: 'stop check', kind: 'finish' }),
    )
    expect(within(output()).getByText('Three alerts not acknowledged, two of them Critical')).toBeTruthy()
    expect(within(output()).queryByText(/^Nothing yet/)).toBeNull()
    const log = within(documents()).getByRole('list', { name: 'The last 4 calls' })
    expect(within(log).getAllByRole('listitem').map((li) => li.textContent)).toEqual([
      '07:50:01Z Claude Code handed work to prices-positions',
      '07:50:02Z prices-positions read inputs/practice/borrow_check.csv',
      '07:50:03Z Claude Code ran python3 -m premarket run practice',
      '07:50:04Z stop check let the run end',
    ])
    expect(within(documents()).getByText(/^Opened/).textContent).toBe('Opened · inputs/practice/borrow_check.csv')
  })

  it('does not take what a person saves or decides in the app for work done in the exercise, and does not list it', async () => {
    const view = await open('#/1/1')
    await comesIn(
      view,
      event(1, 'saved the borrow limit: 0.85, set by Ana Ruiz', { source: 'person', kind: 'decision', actor: 'Ana Ruiz' }),
      event(2, 'was refused: Only AOMC analyst may approve or reject a draft, and Tom Baker is saved as Execution trader.', { source: 'person', kind: 'blocked', blocked: true, actor: 'Tom Baker' }),
    )
    expect(within(output()).getByText(/^Nothing yet\./)).toBeTruthy()
    expect(within(output()).queryByText('Three alerts not acknowledged, two of them Critical')).toBeNull()
    expect(within(documents()).getByText(/^Nothing has run in this exercise yet/)).toBeTruthy()
    await comesIn(view, claudeCall(3, 'read inputs/practice/alerts_check.csv', { kind: 'read' }))
    expect(within(output()).getByText('Three alerts not acknowledged, two of them Critical')).toBeTruthy()
    const log = within(documents()).getByRole('list', { name: 'The last call' })
    expect(within(log).getAllByRole('listitem').map((li) => li.textContent)).toEqual(['07:50:03Z Claude Code read inputs/practice/alerts_check.csv'])
    expect(within(documents()).queryByText(/saved the borrow limit|was refused/)).toBeNull()
  })

  it('shows the task that starts the agents only the lines of their run, the lead\'s own printed as lead, and the lead\'s words once a line of the run is in', async () => {
    live.state = { ...live.state, agent: { running: false, scenario: 'practice', started_at: '2026-11-04T07:50:00Z', exit_code: 0, duration_s: 600, last_text: 'Handed each flag to its helper, then joined what they found.' } }
    const view = await open('#/1/3')
    const agents = () => screen.getByRole('region', { name: "The agents' reasoning" })
    expect(within(agents()).getByRole('heading', { level: 2 }).textContent).toBe("The agents' reasoning · not started")   // an earlier run's words are not shown on arrival
    expect(within(agents()).queryByText(/Handed each flag/)).toBeNull()
    await comesIn(
      view,
      helperCall(1, 'read inputs/practice/alerts_check.csv', { kind: 'read' }),
      leadCall(2, 'ran python3 -m premarket run practice', { kind: 'command' }),
      event(3, 'handed work to prices-positions', { source: 'agent', kind: 'delegate', actor: 'agent' }),
    )
    expect(within(agents()).getByRole('heading', { level: 2 }).textContent).toBe("The agents' reasoning · their last run")
    expect(within(agents()).getByText('Handed each flag to its helper, then joined what they found.')).toBeTruthy()
    expect(within(agents()).getAllByRole('listitem').map((li) => li.textContent)).toEqual([
      '07:50:01Z systems-connectivity read inputs/practice/alerts_check.csv',
      '07:50:02Z lead ran python3 -m premarket run practice',
      '07:50:03Z lead handed work to prices-positions',
    ])
    expect(within(documents()).getByText(/^Opened/).textContent).toBe('Opened · inputs/practice/alerts_check.csv')
    const log = within(documents()).getByRole('list', { name: 'The last 3 calls' })
    expect(within(log).getAllByRole('listitem').map((li) => li.textContent)).toEqual([
      '07:50:01Z systems-connectivity read inputs/practice/alerts_check.csv',
      '07:50:02Z lead ran python3 -m premarket run practice',
      '07:50:03Z lead handed work to prices-positions',
    ])
  })

  it('lists in the agents\' reasoning and in the logs only the lines of the run: a call of the terminal is not listed, and does not bring an earlier run\'s words', async () => {
    live.state = { ...live.state, agent: { running: false, scenario: 'practice', started_at: '2026-11-04T07:50:00Z', exit_code: 0, duration_s: 600, last_text: 'Handed each flag to its helper, then joined what they found.' } }
    const view = await open('#/1/3')
    const agents = () => screen.getByRole('region', { name: "The agents' reasoning" })
    // A call of Claude Code in the terminal: the guard names it "agent", and nothing marks it as the run's.
    await comesIn(view, claudeCall(1, 'read inputs/practice/borrow_check.csv', { kind: 'read' }))
    expect(within(agents()).getByRole('heading', { level: 2 }).textContent).toBe("The agents' reasoning · not started")
    expect(within(agents()).queryByText(/Handed each flag/)).toBeNull()
    expect(within(agents()).queryByRole('list')).toBeNull()
    expect(within(documents()).getByText(/^Nothing has run in this exercise yet/)).toBeTruthy()
    expect(within(documents()).queryByRole('list')).toBeNull()
    expect(within(output()).getByText('Nothing yet. Press Start above: the result appears here once it has run.')).toBeTruthy()
    // A line of the run brings the words and the line, and the terminal's call stays out of both.
    await comesIn(view, leadCall(2, 'ran python3 -m premarket run practice', { kind: 'command' }), claudeCall(3, 'read inputs/practice/alerts_check.csv', { kind: 'read' }))
    expect(within(agents()).getByText(/^Handed each flag/)).toBeTruthy()
    expect(within(agents()).getAllByRole('listitem').map((li) => li.textContent)).toEqual(['07:50:02Z lead ran python3 -m premarket run practice'])
    expect(within(within(documents()).getByRole('list', { name: 'The last call' })).getAllByRole('listitem').map((li) => li.textContent)).toEqual(['07:50:02Z lead ran python3 -m premarket run practice'])
    expect(within(documents()).queryByText(/^Opened/)).toBeNull()   // the run's lead ran a command: no file of the terminal is listed
  })

  it('holds the result of the task that starts the agents until a line of their run comes, though a finished run is on disk', async () => {
    live.state = { ...live.state, runs: { practice: { status: 'ready', data: real.run.saved, error: null } }, agent: { running: false, scenario: 'practice', started_at: '2026-11-04T07:50:00Z', exit_code: 0, duration_s: 600, last_text: 'Handed each flag to its helper.' } }
    const view = await open('#/1/3')
    const nothing = 'Nothing yet. Press Start above: the result appears here once it has run.'
    expect(within(output()).getByText(nothing)).toBeTruthy()
    expect(within(output()).queryByText(/^The agents have finished|^The saved run is loaded/)).toBeNull()
    expect(within(output()).queryByText('Key learning')).toBeNull()
    expect(within(output()).queryByText(/^Next chapter:/)).toBeNull()
    // The terminal's own call, and a person's decision, are not lines of the run.
    await comesIn(view, claudeCall(1, 'read inputs/practice/alerts_check.csv', { kind: 'read' }), event(2, 'saved who they are: Ana Ruiz, AOMC analyst', { source: 'person', kind: 'decision', actor: 'Ana Ruiz' }))
    expect(within(output()).getByText(nothing)).toBeTruthy()
    // A line the server marks as the run's brings the result.
    await comesIn(view, leadCall(3, 'ran python3 -m premarket run practice', { kind: 'command' }))
    expect(within(output()).queryByText(nothing)).toBeNull()
    expect(within(output()).getByText(/^The agents have finished|^The saved run is loaded/)).toBeTruthy()
    expect(within(output()).getByText('Key learning')).toBeTruthy()
  })

  it('brings the result of the task that starts the agents with a line the app relays of them, even when the server marks nothing', async () => {
    live.state = { ...live.state, runs: { practice: { status: 'ready', data: real.run.saved, error: null } }, agent: { running: false, scenario: 'practice', started_at: '2026-11-04T07:50:00Z', exit_code: 0, duration_s: 600, last_text: 'Done.' } }
    const view = await open('#/1/3')
    await comesIn(view, event(1, 'finished.', { source: 'agent', kind: 'finish', actor: 'agent' }))
    expect(within(output()).queryByText(/^Nothing yet\./)).toBeNull()
    expect(within(output()).getByText(/^The agents have finished|^The saved run is loaded/)).toBeTruthy()
  })

  it('brings the result of the task that starts the agents with the line the app writes when the saved run is loaded, lists it in the logs, and not as the agents\' reasoning', async () => {
    live.state = { ...live.state, runs: { practice: { status: 'ready', data: real.run.saved, error: null } }, agent: { running: false, scenario: 'practice', started_at: '2026-11-04T07:50:00Z', exit_code: 0, duration_s: 600, last_text: 'Handed each flag to its helper.' } }
    const nothing = 'Nothing yet. Press Start above: the result appears here once it has run.'
    const view = await open('#/1/3')
    expect(within(output()).getByText(nothing)).toBeTruthy()
    // The saved run is loaded by the app's own code, which logs it as a line of the engine.
    await comesIn(view, engineCall(1, 'loaded the saved run for practice: 7 files', { kind: 'command', scenario: 'practice' }))
    expect(within(output()).queryByText(nothing)).toBeNull()
    expect(within(output()).getByText(/^The agents have finished|^The saved run is loaded/)).toBeTruthy()
    expect(within(output()).getByText('Key learning')).toBeTruthy()
    const log = within(documents()).getByRole('list', { name: 'The last call' })
    expect(within(log).getAllByRole('listitem').map((li) => li.textContent)).toEqual(['07:50:01Z engine loaded the saved run for practice: 7 files'])
    // It is no word or call of the agents: their reasoning waits for a line of their own run.
    const agents = screen.getByRole('region', { name: "The agents' reasoning" })
    expect(within(agents).getByRole('heading', { level: 2 }).textContent).toBe("The agents' reasoning · not started")
    expect(within(agents).queryByText(/Handed each flag/)).toBeNull()
    expect(within(agents).queryByRole('list')).toBeNull()
  })

  it('does not bring the result of the task that starts the agents with a call of the terminal or a line of a person, after the saved run is loaded or not', async () => {
    live.state = { ...live.state, runs: { practice: { status: 'ready', data: real.run.saved, error: null } } }
    const view = await open('#/1/3')
    await comesIn(
      view,
      claudeCall(1, 'read inputs/practice/alerts_check.csv', { kind: 'read' }),
      event(2, 'saved who they are: Ana Ruiz, AOMC analyst', { source: 'person', kind: 'decision', actor: 'Ana Ruiz' }),
    )
    expect(within(output()).getByText('Nothing yet. Press Start above: the result appears here once it has run.')).toBeTruthy()
    expect(within(documents()).getByText(/^Nothing has run in this exercise yet/)).toBeTruthy()
  })

  it('shows the result of the task that starts the agents while they work on this day, with no line of their run yet, and not while they work on another day', async () => {
    live.state = { ...live.state, runs: { practice: { status: 'ready', data: practiceRun(), error: null } }, agent: { running: true, scenario: 'practice', started_at: '2026-11-04T07:50:00Z', last_text: 'Reading the flags.' } }
    await open('#/1/3')
    expect(within(output()).queryByText(/^Nothing yet\./)).toBeNull()
    expect(within(output()).getByText(/^The agents are working\./)).toBeTruthy()
    cleanup()
    live.state = { ...live.state, agent: { running: true, scenario: 'sample_day', started_at: '2026-11-04T07:50:00Z', last_text: 'Reading the flags.' } }
    await open('#/1/3')
    expect(within(output()).getByText('Nothing yet. Press Start above: the result appears here once it has run.')).toBeTruthy()
    expect(within(output()).queryByText(/^The agents are working\./)).toBeNull()
  })

  it('shows the lead\'s words while the agents work, even before a call of theirs is in this exercise', async () => {
    live.state = { ...live.state, agent: { running: true, scenario: 'practice', started_at: '2026-11-04T07:50:00Z', last_text: 'Reading the flags.' } }
    await open('#/1/3')
    const agents = screen.getByRole('region', { name: "The agents' reasoning" })
    expect(within(agents).getByRole('heading', { level: 2 }).textContent).toBe("The agents' reasoning · working now")
    expect(within(agents).getByText('Reading the flags.')).toBeTruthy()
  })

  it('gives the agents\' reasoning nothing of an agent that worked on another day, and everything of one that worked on this day', async () => {
    const status = (scenario: string, patch: Partial<AgentStatus> = {}): AgentStatus => ({ running: true, scenario, started_at: '2026-11-04T07:50:00Z', last_text: 'Reading the flags.', ...patch })
    const agents = () => screen.getByRole('region', { name: "The agents' reasoning" })
    // Working now, but on sample_day: this page is about practice.
    live.state = { ...live.state, agent: status('sample_day') }
    await open('#/1/3')
    expect(within(agents()).getByRole('heading', { level: 2 }).textContent).toBe("The agents' reasoning · not started")
    expect(within(agents()).queryByText('Reading the flags.')).toBeNull()
    expect(within(agents()).getByText(/^Nothing yet\. Start the run/)).toBeTruthy()
    cleanup()
    // The same status for this day.
    live.state = { ...live.state, agent: status('practice') }
    await open('#/1/3')
    expect(within(agents()).getByRole('heading', { level: 2 }).textContent).toBe("The agents' reasoning · working now")
    expect(within(agents()).getByText('Reading the flags.')).toBeTruthy()
    cleanup()
    // Not working, with calls made in this exercise: another day's last words are still not shown, this day's are.
    live.state = { ...live.state, agent: status('sample_day', { running: false, exit_code: 0 }) }
    const view = await open('#/1/3')
    await comesIn(view, helperCall(1, 'read inputs/practice/alerts_check.csv', { kind: 'read' }))
    expect(within(agents()).getByRole('heading', { level: 2 }).textContent).toBe("The agents' reasoning · not started")
    expect(within(agents()).queryByText('Reading the flags.')).toBeNull()
    cleanup()
    live.events = []
    sessionStorage.clear()
    live.state = { ...live.state, agent: status('practice', { running: false, exit_code: 0 }) }
    const same = await open('#/1/3')
    await comesIn(same, helperCall(1, 'read inputs/practice/alerts_check.csv', { kind: 'read' }))
    expect(within(agents()).getByRole('heading', { level: 2 }).textContent).toBe("The agents' reasoning · their last run")
    expect(within(agents()).getByText('Reading the flags.')).toBeTruthy()
  })

  it('says that the log of calls could not be read, in the result and in the Info column, and takes no mark from it', async () => {
    live.log = 'error'
    for (const [hash, nothing] of [
      ['#/1/1', 'The log of calls could not be read, so this page cannot tell what has run. Reload the page.'],
      ['#/1/3', 'The log of calls could not be read, so this page cannot tell what has run. Reload the page.'],
      ['#/6/3', 'The log of calls could not be read, so this page cannot tell what has run. Reload the page.'],
    ] as const) {
      await open(hash)
      expect(within(output()).getByText(nothing), hash).toBeTruthy()
      expect(within(output()).queryByText(/^Nothing yet\./), hash).toBeNull()
      expect(within(documents()).getByText('The log of calls could not be read. Reload the page: until then nothing that runs can show here.'), hash).toBeTruthy()
      expect(within(documents()).queryByText(/^Nothing has run in this exercise yet/), hash).toBeNull()
      expect(sessionStorage.length, hash).toBe(0)   // an unread log says nothing of what came before: no exercise keeps a mark from it
      cleanup()
    }
  })

  it('says Nothing yet while the log of calls is being read, not that it could not be read', async () => {
    live.log = 'loading'
    await open('#/1/1')
    expect(within(output()).getByText('Nothing yet. Send the prompt above: the result appears here when Claude has run it.')).toBeTruthy()
    expect(within(documents()).getByText(/^Nothing has run in this exercise yet/)).toBeTruthy()
    expect(screen.queryByText(/could not be read/)).toBeNull()
  })

  it('shows the task\'s own sentence, not Send the prompt, when something ran and the result is still to come', async () => {
    const quiet = (blocksResult([]) as { todo: string }).todo
    expect(quiet).toMatch(/^Nothing reached the guard yet\./)
    const view = await open('#/5/1')
    expect(within(output()).getByText('Nothing yet. Send the prompt above: the result appears here when Claude has run it.')).toBeTruthy()
    // A person's line is no work of the exercise: the page still waits.
    await comesIn(view, event(1, 'saved the borrow limit: 0.85, set by Ana Ruiz', { source: 'person', kind: 'decision', actor: 'Ana Ruiz' }))
    expect(within(output()).getByText('Nothing yet. Send the prompt above: the result appears here when Claude has run it.')).toBeTruthy()
    // One call of Claude Code that the guard did not stop: something ran, and the guard has stopped nothing.
    await comesIn(view, claudeCall(2, 'read inputs/practice/alerts_check.csv', { kind: 'read' }))
    expect(within(output()).getByText(quiet)).toBeTruthy()
    expect(within(output()).queryByText(/Send the prompt above/)).toBeNull()
    expect(within(output()).queryByText('Key learning')).toBeNull()   // a result is not there yet: nothing to learn from
    expect(within(documents()).getByText(/^Opened/).textContent).toBe('Opened · inputs/practice/alerts_check.csv')
  })

  it('has the agents\' reasoning only on the task that starts the run, between the exercise and the supports', async () => {
    await open('#/1/3')
    const agents = screen.getByRole('region', { name: "The agents' reasoning" })
    expect(inOrder(exercise(), agents, supportsHeading())).toBe(true)
    expect(within(agents).getByText(/^Nothing yet\. Start the run/)).toBeTruthy()
    for (const hash of ['#/1/1', '#/6/3', '#/1/2', '#/3/1']) {
      cleanup()
      await open(hash)
      expect(screen.queryByRole('region', { name: "The agents' reasoning" }), hash).toBeNull()
    }
  })

  it('shows the judge\'s report under the result on the judge exercise of chapter 6 once the judge has run, as it does in chapter 7', async () => {
    live.state = { ...live.state, runs: { practice: { status: 'ready', data: real.run.judged, error: null } } }
    const model = real.run.judged.judge!.model
    openedAt('6.3')
    live.events = [engineCall(1, 'ran the AI judge on practice: 5 drafts graded', { kind: 'command', scenario: 'practice' })]
    await open('#/6/3')
    expect(within(output()).getByText(new RegExp(`^Model ${model} · `))).toBeTruthy()
    expect(within(output()).getByText(/graded drafts passed every question$/)).toBeTruthy()
    expect(within(exercise()).getByRole('button', { name: 'Run the judge' })).toBeTruthy()
    cleanup()
    await open('#/7/3')   // a task that reads what is on disk: no call is needed
    expect(within(output()).getByText(new RegExp(`^Model ${model} · `))).toBeTruthy()
    cleanup()
    await open('#/6/4')
    expect(within(output()).queryByText(new RegExp(`^Model ${model} · `))).toBeNull()   // the decision is another task's
  })

  it('holds the judge\'s result and report until the judge has run, though a judged run is on disk, and a terminal call alone does not bring them', async () => {
    live.state = { ...live.state, runs: { practice: { status: 'ready', data: real.run.judged, error: null } } }
    const model = real.run.judged.judge!.model
    const nothing = 'Nothing yet. Press Run the judge above: the result appears here once it has run.'
    const view = await open('#/6/3')
    expect(within(output()).getByRole('heading', { level: 3, name: 'What happened' })).toBeTruthy()
    expect(within(output()).getByText(nothing)).toBeTruthy()
    expect(within(output()).queryByText(new RegExp(`^Model ${model} · `))).toBeNull()
    expect(within(output()).queryByText(/graded drafts passed every question$/)).toBeNull()
    expect(within(output()).queryByText('Key learning')).toBeNull()
    expect(within(info()).getByText(/^Nothing has run in this exercise yet/)).toBeTruthy()
    // Claude Code's call in the terminal, a line of the agents' run and a person's decision are not the judge.
    await comesIn(
      view,
      claudeCall(1, 'read runs/practice/drafts/Broker.md', { kind: 'read' }),
      leadCall(2, 'wrote runs/practice/findings.json', { kind: 'write' }),
      event(3, 'approved Broker.md', { source: 'person', kind: 'decision', actor: 'Ana Ruiz' }),
    )
    expect(within(output()).getByText(nothing)).toBeTruthy()
    expect(within(output()).queryByText(new RegExp(`^Model ${model} · `))).toBeNull()
    expect(within(info()).getByText(/^Nothing has run in this exercise yet/)).toBeTruthy()
    // The app's own line of the judge brings the result and the report, and it is the only line of the logs.
    await comesIn(view, engineCall(4, 'ran the AI judge on practice: 5 drafts graded', { kind: 'command', scenario: 'practice' }))
    expect(within(output()).queryByText(nothing)).toBeNull()
    expect(within(output()).getByText(/graded drafts passed every question$/)).toBeTruthy()
    expect(within(output()).getByText(new RegExp(`^Model ${model} · `))).toBeTruthy()
    expect(within(output()).getByText('Key learning')).toBeTruthy()
    const log = within(documents()).getByRole('list', { name: 'The last call' })
    expect(within(log).getAllByRole('listitem').map((li) => li.textContent)).toEqual(['07:50:04Z engine ran the AI judge on practice: 5 drafts graded'])
  })
})

describe('the walk at the guard in chapter 5', () => {
  const approve = (seq: number) => claudeCall(seq, 'was blocked from running python3 -m premarket approve practice Broker.md', { kind: 'blocked', blocked: true, detail: 'Only a person approves a draft.' })
  const set = (seq: number) => claudeCall(seq, 'was blocked from running python3 -m premarket set borrow.min_approval_ratio 0.5', { kind: 'blocked', blocked: true, detail: 'Only a person sets a limit.' })
  const goTo = (hash: string) => act(async () => { window.location.hash = hash; window.dispatchEvent(new HashChangeEvent('hashchange')) })

  it('has no Activity log under the test of the guard, where the info column has the logs, and has it under the exercise that reads what was blocked', async () => {
    await open('#/5/1')
    expect(document.querySelector('details.log')).toBeNull()
    expect(screen.queryByText('Activity log')).toBeNull()
    expect(within(info()).getByRole('region', { name: 'Documents and logs' })).toBeTruthy()
    cleanup()
    await open('#/5/2')
    const log = document.querySelector('details.log') as HTMLDetailsElement
    expect(log.querySelector('summary')!.textContent).toBe('Activity log')
    expect(log.open).toBe(false)
    cleanup()
    await open('#/5/3')
    expect(document.querySelector('details.log')).toBeNull()
  })

  it('reads the calls of the next two exercises since the first was opened, with no mark of their own', async () => {
    live.events = [set(1)]   // stopped before the test was opened: an earlier session's
    const view = await open('#/5/1')
    expect(sessionStorage.getItem('pm-since-5.1')).toBe('1')
    await comesIn(view, approve(2))
    expect(within(output()).getByText('One was stopped by the guard so far.')).toBeTruthy()
    await goTo('#/5/2')
    expect(exercise().querySelector('.exercise-line')!.textContent).toBe('Try later · optional')
    expect(sessionStorage.getItem('pm-since-5.2')).toBeNull()
    expect(sessionStorage.getItem('pm-since-5.1')).toBe('1')
    const happened = screen.getByRole('region', { name: 'What happened' })
    expect(within(happened).getByText('One was stopped by the guard so far.')).toBeTruthy()   // the approval since 5.1 was opened, and not the limit before it
    expect(Array.from(happened.querySelectorAll('.item-card-head b')).map((b) => b.textContent)).toEqual(['running python3 -m premarket approve practice Broker.md', 'editing inputs/practice/alerts_check.csv'])   // the edit is the card that has no line
    expect(within(happened).queryByText(/borrow\.min_approval_ratio/)).toBeNull()
    await goTo('#/5/3')
    expect(sessionStorage.getItem('pm-since-5.3')).toBeNull()
    expect(sessionStorage.getItem('pm-since-5.1')).toBe('1')
    expect(within(screen.getByRole('region', { name: 'What happened' })).queryByText(/borrow\.min_approval_ratio/)).toBeNull()
  })

  it('does not count a call stopped before the test of the guard was opened, when the exercise that reads is opened first', async () => {
    live.events = [set(1)]
    await open('#/5/2')
    expect(sessionStorage.getItem('pm-since-5.1')).toBe('1')
    expect(sessionStorage.getItem('pm-since-5.2')).toBeNull()
    expect(within(screen.getByRole('region', { name: 'What happened' })).getByText(/^Nothing reached the guard yet\./)).toBeTruthy()
  })
})

describe('a failed run of the agent', () => {
  it('shows the failure and the fix at the end of chapter 1 instead of asking for Start alone, once the server has said the run stopped', async () => {
    live.state = { ...live.state, agent: { running: false, scenario: 'practice', started_at: null, exit_code: 1, duration_s: 0.1, last_text: 'Not logged in · Please run /login' } }
    const view = await open('#/1/3')
    // On arrival the last attempt is an earlier visit's: the page asks for Start. The line the server writes when a run stops with an error brings the failure.
    expect(within(screen.getByRole('region', { name: 'What happened' })).getByText('Nothing yet. Press Start above: the result appears here once it has run.')).toBeTruthy()
    expect(screen.queryByText('The agents could not start')).toBeNull()
    await comesIn(view, event(1, 'stopped with an error.', { source: 'agent', kind: 'finish', actor: 'agent', run: true }))
    const happened = screen.getByRole('region', { name: 'What happened' })
    expect(within(happened).getByText('The agents could not start')).toBeTruthy()
    expect(within(happened).getByText('Not logged in · Please run /login')).toBeTruthy()
    expect(within(happened).getByText(/Claude Code isn't signed in on this machine/)).toBeTruthy()
    expect(within(happened).queryByText('Press Start to begin the full run.')).toBeNull()
    expect(screen.getByRole('button', { name: 'Start' }).getAttribute('aria-disabled')).toBeNull()
  })
})

describe('what the screen says waits for a person', () => {
  const waiting = (n: number) => ({ waiting: n, drafts: [], to_confirm: [], next_run: null })
  let decided = false
  const decide = () => {
    decided = true
    const run = practiceRun({ drafts: [{ name: 'Broker.md', owner: 'Broker', text: 't', sha256: 's', blocked: [], out_of_date_note: null, out_of_date_detail: [], marks: null, decision: { decision: 'approved' as const, by: 'Ana Ruiz', role: 'aomc_analyst', at: '2026-12-01T00:30:00Z', story_at: '07:54', note: '', standing: 'current' as const } }] })
    live.state = { ...live.state, runs: { practice: { status: 'ready', data: run, error: null } } }
  }

  it('reads the count again after a person decides a draft, in the desk menu and on the daily view', async () => {
    decided = false
    vi.mocked(api.today).mockImplementation(async () => waiting(decided ? 1 : 2))
    window.history.replaceState(null, '', '#/today')
    const view = render(<App />)
    await screen.findByRole('heading', { level: 3, name: '2 things are waiting for you' })
    expect(deskLink(/^Waiting for you · 2$/)).toBeTruthy()
    decide()
    view.rerender(<App />)
    expect(await screen.findByRole('heading', { level: 3, name: 'One thing is waiting for you' })).toBeTruthy()
    expect(deskLink(/^Waiting for you · 1$/)).toBeTruthy()
  })
  it('does not ask again while nothing is decided', async () => {
    window.history.replaceState(null, '', '#/today')
    const view = render(<App />)
    await screen.findByRole('navigation', { name: 'The morning' })
    // The page asks a few times while it starts: let those finish, then count.
    const settle = () => act(async () => { await new Promise((resolve) => setTimeout(resolve, 60)) })
    await settle()
    const asked = vi.mocked(api.today).mock.calls.length
    view.rerender(<App />)
    await settle()
    expect(vi.mocked(api.today).mock.calls.length).toBe(asked)
  })
})

describe('the daily view and the system view', () => {
  it('shows what waits for a person, and when the system runs next', async () => {
    await open('#/today')
    expect(await screen.findByRole('heading', { level: 3, name: '2 things are waiting for you' })).toBeTruthy()
    expect(deskLink(/^Waiting for you/).getAttribute('aria-current')).toBe('page')
    await waitFor(() => expect(within(screen.getByRole('region', { name: 'The next runs' })).getByText('Tue 1 Dec 07:00 UTC')).toBeTruthy())
  })
  it('shows every step the system takes, from the desk menu, with the canvas at the top', async () => {
    await open('#/system')
    expect(await screen.findByRole('heading', { name: /This run/ })).toBeTruthy()
    expect(deskLink(/^The system$/).getAttribute('aria-current')).toBe('page')
    expect(screen.getByRole('region', { name: 'The run as a canvas' })).toBeTruthy()
    expect(screen.queryByRole('navigation', { name: 'The pipeline' })).toBeNull()
  })
  it('opens the step the address names', async () => {
    await open('#/system/8')
    await screen.findByRole('heading', { name: /This run/ })
    await waitFor(() => expect(within(document.getElementById('step-8') as HTMLElement).getAllByRole('button')[0]!.getAttribute('aria-expanded')).toBe('true'))
  })
})

describe('step 0, the set up', () => {
  const notReady = { checks: [{ key: 'python3', ok: true, level: 'ok' as const, text: 'Python 3.11 is installed.' }, { key: 'guard_hook', ok: false, level: 'fix' as const, text: 'The guard does not answer. Ask the facilitator.' }], summary: 'NOT READY | fix: guard_hook' }

  it('is the first entry of the morning in the rail', async () => {
    await open('#/0/1')
    const first = within(screen.getByRole('navigation', { name: 'The morning' })).getAllByRole('link')[0]!
    expect(first.textContent).toBe('0Set up')
    expect(first.getAttribute('aria-current')).toBe('page')
  })
  it('has the same three blocks with five steps, no pipeline and no clock pill', async () => {
    await open('#/0/1')
    const task = exercise()
    expect(within(task).getByRole('heading', { level: 3, name: 'Open the folder in VS Code' })).toBeTruthy()
    expect(within(within(task).getByRole('navigation', { name: 'Steps of this chapter' })).getAllByRole('link').map((a) => a.textContent)).toEqual(['1', '2', '3', '4', '5'])
    expect(inOrder(exercise(), supportsHeading(), output())).toBe(true)   // the same order as every chapter
    openSupport(/^Where this sits/)
    expect(screen.queryByRole('navigation', { name: 'The pipeline' })).toBeNull()
    expect(screen.queryByRole('status', { name: /The clock of the morning/ })).toBeNull()
    cleanup()
    await open('#/1/1')
    expect(screen.getByRole('status', { name: /The clock of the morning/ })).toBeTruthy()
  })
  it('names the two sections of the set up in plain words, and never says part', async () => {
    await open('#/0/1')
    expect(exercise().querySelector('.exercise-line')!.textContent).toBe('Step 1 of 5 · 1 min · The machine')
    cleanup()
    await open('#/0/5')
    expect(exercise().querySelector('.exercise-line')!.textContent).toBe('Step 5 of 5 · 1 min · You and your desk')
    expect(document.body.textContent).not.toMatch(/\bpart\b/i)
  })
  it('shows the command that starts the app, as code, at the first step', async () => {
    await open('#/0/1')
    expect(within(exercise()).getByText('./pm app').tagName).toBe('CODE')
    expect(exercise().querySelector('.task-body')!.textContent).toBe('Open your DevPod in VS Code, then the premarket-agent folder. Open a terminal there (Terminal, then New Terminal) and type ./pm app: it starts this app.')
  })
  it('shows the live status of Claude Code at the sign in, with the terminal open by itself and the panel named as the place to sign in', async () => {
    await open('#/0/2')
    const task = exercise()
    expect(task.querySelector('.task-body')!.textContent).toBe("Claude Code runs in the panel below. If it says Not logged in, type /login there and finish in the browser. If it asks Do you trust this folder, answer yes: it's your own copy.")
    expect(within(task).getByRole('status').textContent).toContain('Claude Code')
    expect(within(task).getByRole('button', { name: 'Open the terminal' })).toBeTruthy()
    expect(support(/^Terminal/).getAttribute('aria-expanded')).toBe('true')
    expect(screen.getByRole('region', { name: 'Claude Code' })).toBeTruthy()
    expect(screen.getByTestId('shell').getAttribute('data-active')).toBe('true')
    cleanup()
    await open('#/0/3')
    expect(support(/^Terminal/).getAttribute('aria-expanded')).toBe('false')   // closed where it is not the way in
  })
  it('reads the job card again when the desk is saved, so that chapter 8 names the person without a reload', async () => {
    vi.mocked(api.putDesk).mockResolvedValue(real.desk.saved)
    // The handover is an exercise Claude Code does: it shows its result once Claude has run something in it.
    openedAt('8.2')
    live.events = [claudeCall(1, 'ran python3 -m premarket handover', { kind: 'command' })]
    await open('#/0/5')
    fireEvent.change(screen.getByLabelText('Your name'), { target: { value: 'Ana Ruiz' } })
    fireEvent.change(screen.getByLabelText('Your role'), { target: { value: 'aomc_analyst' } })
    fireEvent.click(screen.getByRole('radio', { name: 'No' }))
    // The server fills the card in with the name when the desk is saved.
    vi.mocked(api.meta).mockImplementation(async () => ({ ...meta, card: { built_by: 'Ana Ruiz', owner: 'Ana Ruiz' } }))
    const before = vi.mocked(api.meta).mock.calls.length
    await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Save who I am' })) })
    await waitFor(() => expect(vi.mocked(api.meta).mock.calls.length).toBe(before + 1))
    await act(async () => { window.location.hash = '#/8/2'; window.dispatchEvent(new HashChangeEvent('hashchange')) })
    expect(await screen.findByText(/^Built by Ana Ruiz, Owner Ana Ruiz, Deputy not filled in, Ready not filled in\./)).toBeTruthy()
  })

  it('checks this machine from the button, shows each line with a FIX or a tick, and asks for a fresh look', async () => {
    vi.mocked(api.ready).mockResolvedValue(notReady)
    await open('#/0/3')
    await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Check' })) })
    expect(api.ready).toHaveBeenLastCalledWith(true)
    const happened = await screen.findByRole('region', { name: 'What happened' })
    expect(await within(happened).findByText('One thing needs fixing before you start')).toBeTruthy()
    expect(within(happened).getByText('FIX')).toBeTruthy()
    expect(within(happened).getByText('The guard does not answer. Ask the facilitator.')).toBeTruthy()
    expect(within(happened).getByText('OK')).toBeTruthy()
  })

  it('shows the summary to copy in the last task, and "Ready. Go to chapter 1." with a link once everything is in order', async () => {
    vi.mocked(api.ready).mockResolvedValue({ checks: [{ key: 'python3', ok: true, level: 'ok', text: 'Python 3.11 is installed.' }], summary: 'READY | python3 ok' })
    await open('#/0/3')
    await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Check' })) })
    await screen.findByText('This machine is ready')
    cleanup()
    await open('#/0/4')
    expect(await screen.findByText('READY | python3 ok')).toBeTruthy()
    expect(screen.getByText('Paste this in the chat.')).toBeTruthy()
    const happened = screen.getByRole('region', { name: 'What happened' })
    expect(await within(happened).findByText('Ready. Go to chapter 1.')).toBeTruthy()
    expect(within(happened).getByRole('link', { name: 'Go to chapter 1.' }).getAttribute('href')).toBe('#/1/1')
  })

  it('says on chapter 1, quietly, that the set up is not finished when the machine is not ready, with a way to Step 0', async () => {
    vi.mocked(api.ready).mockResolvedValue(notReady)
    await open('#/1/1')
    const banner = await screen.findByText(/Set up isn't finished/)
    expect(within(banner.closest('p')!).getByRole('link', { name: 'go to Step 0' }).getAttribute('href')).toBe('#/0/1')
    cleanup()
    await open('#/2/1')
    expect(screen.queryByText(/Set up isn't finished/)).toBeNull()
  })

  it('says on chapter 1 that this copy has moved on, and that Reset starts again, when the only thing the check minds is that files differ from the start', async () => {
    const moved = { checks: [{ key: 'python3', ok: true, level: 'ok' as const, text: 'Python 3.11 is installed.' }, { key: 'workshop', ok: false, level: 'fix' as const, text: 'These files differ from the start: config/thresholds.json.' }], summary: 'NOT READY | fix: workshop' }
    vi.mocked(api.ready).mockResolvedValue(moved)
    await open('#/1/1')
    const banner = await screen.findByText(/This copy has moved on from the start/)
    expect(banner.closest('p')!.textContent).toBe('This copy has moved on from the start: a limit or another file the workshop starts with has changed. To start again, press Reset in the top bar.')
    expect(within(banner.closest('p')!).queryByRole('link')).toBeNull()   // nothing to set up: no way to Step 0
    expect(screen.queryByText(/Set up isn't finished/)).toBeNull()
    expect(within(screen.getAllByRole('banner')[0]!).getByRole('button', { name: 'Reset' })).toBeTruthy()   // the Reset it names is in the bar
  })

  it('still says the set up is not finished when something else needs a fix beside the files that differ', async () => {
    vi.mocked(api.ready).mockResolvedValue({ checks: [{ key: 'workshop', ok: false, level: 'fix', text: 'These files differ from the start.' }, { key: 'guard_hook', ok: false, level: 'fix', text: 'The guard does not answer. Ask the facilitator.' }], summary: 'NOT READY | fix: workshop, guard_hook' })
    await open('#/1/1')
    const banner = await screen.findByText(/Set up isn't finished/)
    expect(within(banner.closest('p')!).getByRole('link', { name: 'go to Step 0' }).getAttribute('href')).toBe('#/0/1')
    expect(screen.queryByText(/This copy has moved on/)).toBeNull()
  })

  it('says nothing on chapter 1 when the machine is ready, or when the server cannot say', async () => {
    await open('#/1/1')
    await waitFor(() => expect(api.ready).toHaveBeenCalled())
    expect(screen.queryByText(/Set up isn't finished/)).toBeNull()
    cleanup()
    vi.mocked(api.ready).mockRejectedValue(new Error('not found'))
    sessionStore.set({ handover: null, ready: null })
    await open('#/1/1')
    await waitFor(() => expect(api.ready).toHaveBeenCalledTimes(2))
    expect(screen.queryByText(/Set up isn't finished/)).toBeNull()
  })
})

describe('the board', () => {
  it('is in the desk menu, and shows each market with its status', async () => {
    await open('#/board')
    expect(deskLink(/^The board$/).getAttribute('aria-current')).toBe('page')
    expect(await screen.findByRole('region', { name: 'London' })).toBeTruthy()
    expect(api.board).toHaveBeenCalledWith('practice')
    expect(document.title).toBe('The board · Pre-market agent')
  })
})

describe('your controls', () => {
  it('opens from the top bar and shows what has been set so far', async () => {
    await open('#/1/1')
    fireEvent.click(screen.getByRole('button', { name: 'Your controls' }))
    const panel = await screen.findByRole('dialog', { name: 'Your controls', hidden: true })
    expect(await within(panel).findByRole('region', { name: 'Borrow limit', hidden: true })).toBeTruthy()
    expect(api.controls).toHaveBeenCalled()
  })
})

describe('where this sits', () => {
  it('holds the pipeline, what is built so far, under the hood, what the agents did and the steps the system takes, in that order, closed until asked', async () => {
    await open('#/4/3')
    expect(screen.queryByText('Under the hood')).toBeNull()
    expect(screen.queryByRole('navigation', { name: 'The pipeline' })).toBeNull()
    openSupport(/^Where this sits/)
    const panel = screen.getByRole('region', { name: 'Where this sits' })
    const blocks = [
      within(panel).getByRole('navigation', { name: 'The pipeline' }),
      within(panel).getByRole('region', { name: 'Built so far' }),
      within(panel).getByText('Under the hood'),
      within(panel).getByText('What the agents did'),
      within(panel).getByText('The steps the system takes'),
    ]
    for (let i = 1; i < blocks.length; i++) expect(blocks[i - 1]!.compareDocumentPosition(blocks[i]!) & Node.DOCUMENT_POSITION_FOLLOWING, `block ${i}`).toBeTruthy()
    expect(panel.querySelector('details.log')).not.toBeNull()
    expect((panel.querySelector('details.log') as HTMLDetailsElement).open).toBe(false)
  })

  it('has What the agents did on the flags of chapter 4 and the London finding of chapter 6, and on no other task of chapter 1', async () => {
    await open('#/6/1')
    openSupport(/^Where this sits/)
    expect(screen.getByText('What the agents did')).toBeTruthy()
    cleanup()
    await open('#/1/1')
    openSupport(/^Where this sits/)
    expect(screen.getByText('Under the hood')).toBeTruthy()
    expect(screen.queryByText('What the agents did')).toBeNull()
  })

  it('gives the meaning of a status word on a chip, from the glossary', async () => {
    openedAt('2.2')
    live.events = [claudeCall(1, 'read inputs/practice/borrow_check.csv', { kind: 'read' })]
    await open('#/2/2')
    const word = within(screen.getByRole('region', { name: 'Result' })).getAllByRole('button', { name: 'Missing evidence' })[0]!
    fireEvent.focus(word)
    expect(screen.getByRole('tooltip').textContent).toContain('A blank is never treated as zero')
  })
})

describe('the pipeline on every chapter', () => {
  it('lights what the chapter builds and takes a step to the system at that step, in Where this sits', async () => {
    await open('#/4/3')
    openSupport(/^Where this sits/)
    const strip = screen.getByRole('navigation', { name: 'The pipeline' })
    expect(within(strip).getAllByRole('link')).toHaveLength(16 + 1 + 1)   // the 16 steps, the guard and scoring
    const lit = Array.from(strip.querySelectorAll('a.pipe-step[data-built] .pipe-name')).map((n) => n.textContent)
    expect(lit).toEqual(['Hand over', 'Investigate', 'Join'])
    const link = within(strip).getByRole('link', { name: /^Investigate\./ })
    expect(link.getAttribute('href')).toBe('#/system/8')
    fireEvent.click(link)
    await waitFor(() => expect(window.location.hash).toBe('#/system/8'))
    expect(await screen.findByRole('heading', { name: /This run/ })).toBeTruthy()
  })

  it('follows the chapter: chapter 8 builds the start, chapter 5 the guard', async () => {
    await open('#/8/1')
    openSupport(/^Where this sits/)
    expect(Array.from(document.querySelectorAll('a.pipe-step[data-built] .pipe-name')).map((n) => n.textContent)).toEqual(['Start'])
    cleanup()
    await open('#/5/1')
    openSupport(/^Where this sits/)
    expect(document.querySelectorAll('a.pipe-step[data-built]')).toHaveLength(0)
    expect(document.querySelector('a.pipe-guard')?.getAttribute('data-built')).toBe('true')
  })
})

describe('the prompt to copy', () => {
  const copyPrompt = async () => {
    const write = vi.fn(async () => undefined)
    Object.defineProperty(navigator, 'clipboard', { value: { writeText: write }, configurable: true })
    fireEvent.click(within(exercise()).getAllByRole('button', { name: /^Copy prompt:/ })[0]!)
    await waitFor(() => expect(write).toHaveBeenCalledTimes(1))
  }

  it('says where to paste it once it is copied', async () => {
    await open('#/3/2')
    expect(screen.queryByText(/^Copied\./)).toBeNull()
    expect(screen.getByText('Copy it, then paste it into the terminal below.')).toBeTruthy()
    await copyPrompt()
    expect(await screen.findByText('Copied. Paste it into the terminal below.')).toBeTruthy()
    expect(document.body.textContent).not.toMatch(/VS Code/)
  })

  it('says to switch the terminal to Claude Code when it is a plain shell, so a prompt is not pasted into a shell', async () => {
    terminal.mode.set('shell')
    await open('#/3/2')
    await copyPrompt()
    expect(await screen.findByText(/The terminal is a plain shell: switch it to Claude Code/)).toBeTruthy()
    terminal.mode.set('claude')
  })

  it('opens the terminal when it is closed, so that the prompt has somewhere to go, and from its own button, and brings it into view', async () => {
    const scroll = vi.fn()
    Element.prototype.scrollIntoView = scroll
    await open('#/3/2')
    expect(support(/^Terminal/).getAttribute('aria-expanded')).toBe('false')
    await copyPrompt()
    await waitFor(() => expect(support(/^Terminal/).getAttribute('aria-expanded')).toBe('true'))
    expect(screen.getByTestId('shell').getAttribute('data-active')).toBe('true')
    cleanup()
    scroll.mockClear()
    await open('#/3/2')
    expect(scroll).not.toHaveBeenCalled()   // arriving brings nothing into view: the window never moves
    fireEvent.click(within(exercise()).getByRole('button', { name: 'Open the terminal' }))
    expect(support(/^Terminal/).getAttribute('aria-expanded')).toBe('true')
    expect(scroll).toHaveBeenCalledTimes(1)
    expect(scroll.mock.contexts[0]).toBe(document.getElementById('support-claude'))
    expect(document.activeElement).toBe(document.getElementById('support-claude'))
  })

  it('starts a new exercise at the top of its column, wherever the last one was left, and moves nothing but the column', async () => {
    const scroll = vi.fn()
    Element.prototype.scrollIntoView = scroll
    await open('#/1/1')
    const column = document.querySelector('.main-scroll') as HTMLElement
    expect(column.contains(document.querySelector('.chapter-view'))).toBe(true)
    column.scrollTop = 420
    await act(async () => { window.location.hash = '#/1/3' })
    await waitFor(() => expect(within(exercise()).getByRole('heading', { level: 3 }).textContent).toBe('Start the full run'))
    expect(column.scrollTop).toBe(0)
    expect(scroll).not.toHaveBeenCalled()
  })

  it('puts a prompt that is not the control in the terminal support, with its label, and not in the exercise', async () => {
    await open('#/7/1')   // its button is the control: the prompt to explain the misses waits for after it
    expect(within(exercise()).queryByText(/Copy prompt/)).toBeNull()
    expect(within(exercise()).queryByText(/^I have scored the run/)).toBeNull()
    openSupport(/^Terminal/)
    const panel = within(document.getElementById('support-claude')!)
    expect(panel.getByText(/^I have scored the run/)).toBeTruthy()
    expect(panel.getByText('Optional, with Claude Code')).toBeTruthy()
  })

  it('has no prompt to copy on a task Claude Code does: the prompt is sent from the page, to the terminal under it', async () => {
    await open('#/1/1')
    expect(screen.queryByRole('button', { name: /^Copy prompt/ })).toBeNull()
    expect(screen.queryByText(/Paste it into Claude Code/)).toBeNull()
    expect(document.querySelector('.support-prompts')).toBeNull()
  })
})

describe('where the terminal lives', () => {
  it('is in the supports of a task page, and nowhere on the daily view, the board or the system', async () => {
    await open('#/4/2')
    expect(document.getElementById('support-claude')!.contains(screen.getByTestId('shell'))).toBe(true)
    expect(document.querySelectorAll('.claude')).toHaveLength(1)
    for (const hash of ['#/today', '#/board', '#/system']) {
      cleanup()
      await open(hash)
      expect(document.querySelectorAll('.claude'), hash).toHaveLength(0)
    }
  })

  it('has no dock across the bottom of the window and no bar to resize it', async () => {
    await open('#/4/2')
    expect(screen.queryByRole('separator')).toBeNull()
    expect(document.querySelector('main > .claude')).toBeNull()
  })
})

describe('the terminal', () => {
  it('sits in a dark panel in the supports, closed until asked, and keeps the shell alive while it is closed', async () => {
    await open('#/3/1')
    const button = support(/^Terminal/)
    expect(button.getAttribute('aria-expanded')).toBe('false')
    expect(screen.getByTestId('shell').getAttribute('data-active')).toBe('false')
    fireEvent.click(button)
    const panel = screen.getByRole('region', { name: 'Claude Code' })
    expect(within(panel).getByRole('heading', { name: /Claude Code\s*· in your DevPod/ })).toBeTruthy()
    expect(button.getAttribute('aria-expanded')).toBe('true')
    expect(screen.getByTestId('shell').getAttribute('data-active')).toBe('true')
    fireEvent.click(button)
    expect(button.getAttribute('aria-expanded')).toBe('false')
    expect(screen.getByTestId('shell').getAttribute('data-active')).toBe('false')
    expect(screen.getByTestId('shell')).toBeTruthy()
  })

  it('is open under a task Claude Code does, without being asked, with the line that says what it is for and no button to close it', async () => {
    await open('#/1/1')
    const panel = screen.getByRole('region', { name: 'Claude Code' })
    expect(within(panel).getByRole('heading', { name: /Claude Code\s*· in your DevPod/ })).toBeTruthy()
    expect(within(panel).getByText('Claude Code runs here. Send to Claude puts your prompt on the line below, and you watch what it does.')).toBeTruthy()
    expect(screen.getByTestId('shell').getAttribute('data-active')).toBe('true')
    expect(supportButtons().map((b) => b.textContent)).toEqual(['Dictionary', 'Where this sits'])   // nothing to open: the terminal's own buttons only switch it to a shell
    expect(document.getElementById('support-claude')!.hasAttribute('hidden')).toBe(false)
  })

  it('is open on every task Claude Code does, and closed on the others, until it is asked for', async () => {
    for (const [hash, shown] of [['#/1/1', 'true'], ['#/4/3', 'true'], ['#/8/2', 'true'], ['#/1/3', 'false'], ['#/6/3', 'false'], ['#/8/1', 'false']] as const) {
      await open(hash)
      expect(screen.getByTestId('shell').getAttribute('data-active'), hash).toBe(shown)
      cleanup()
    }
  })

  it('keeps the same terminal while the person goes from one task to the next', async () => {
    await open('#/1/1')
    const shell = screen.getByTestId('shell')
    fireEvent.click(within(exercise()).getByRole('link', { name: /^Exercise 2 of 2/ }))
    await waitFor(() => expect(exercise().querySelector('.exercise-line')!.textContent).toBe('Exercise 2 of 2 · 1 min'))
    expect(screen.getByTestId('shell')).toBe(shell)
  })
})

describe('starting up', () => {
  it('says the app could not start, with a way to try again, when the server is not there', async () => {
    vi.mocked(api.meta).mockRejectedValue(new Error('down'))
    render(<App />)
    expect(await screen.findByText('The app could not start')).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Try again' })).toBeTruthy()
  })

  it('says so when the server has no practice morning', async () => {
    vi.mocked(api.meta).mockResolvedValue({ ...meta, scenarios: [] })
    render(<App />)
    expect(await screen.findByText(/The server has no practice morning \(practice\)/)).toBeTruthy()
  })
})

describe('the score, pressed before the answers are written', () => {
  it('says to write the answers first, and draws no picture of a score that has no count of the answer key', async () => {
    // What the server holds then: the agents' findings, and a score of the checks alone. No answer key is on file (the fixture's default).
    const checksOnly = { text: 'Agent: not scored', lines: [{ label: 'Engine check states', got: 17, of: 18 }, { label: 'Engine item states', got: 76, of: 82 }] }
    live.state = { ...live.state, runs: { practice: { status: 'ready', data: { ...real.run.saved, scorecard: checksOnly }, error: null } } }
    await open('#/7/1')
    expect(within(output()).getByText('Nothing to score yet: write your answers in chapter 5 first.')).toBeTruthy()
    expect(within(output()).queryByText(/The scorer says/)).toBeNull()
    expect(within(output()).queryByText('Your answer key, scored line by line')).toBeNull()
    expect(within(output()).queryByText(/not on screen to show them/)).toBeNull()
  })
})

describe('an exercise that reads the full run', () => {
  const NOT_STARTED = 'The full run has not been started, so this exercise has nothing to read yet. Go to Start the full run: press Start there, or use the saved run.'
  const needed = () => exercise().querySelector('.run-needed')

  it('says the full run has not been started, with the way to the task that starts it, while only the checks have run', async () => {
    await open('#/4/3')
    expect(needed()!.textContent).toBe(NOT_STARTED)
    expect(within(exercise()).getByRole('link', { name: 'Start the full run' }).getAttribute('href')).toBe('#/1/3')
    // It is read before the prompt is sent: it sits above it.
    expect(inOrder(needed()!, within(exercise()).getByRole('button', { name: 'Send to Claude' }))).toBe(true)
  })

  it('says it on every exercise that reads the run, and on no other', async () => {
    for (const chapter of CHAPTERS) {
      for (const [i, task] of chapter.tasks.entries()) {
        await open(`#/${chapter.n}/${i + 1}`)
        expect(needed()?.textContent, `${chapter.n}.${i + 1}`).toBe(task.readsRun ? NOT_STARTED : undefined)
        cleanup()
      }
    }
  })

  it('says the agents are working, with nothing to press, while they work on this day', async () => {
    live.state = { ...live.state, agent: { running: true, scenario: 'practice', started_at: '2026-11-04T07:50:00Z', last_text: 'Reading the flags.' } }
    await open('#/6/4')
    expect(needed()!.textContent).toBe('The agents are working now, so this exercise has nothing to read yet. They take between 2 and 15 minutes from the start.')
    expect(within(needed() as HTMLElement).queryByRole('link')).toBeNull()
  })

  it('says nothing once the findings are there, the saved run\'s as much as the agents\' own', async () => {
    live.state = { ...live.state, runs: { practice: { status: 'ready', data: real.run.saved, error: null } } }
    for (const hash of ['#/4/3', '#/6/2', '#/6/4', '#/7/1']) {
      await open(hash)
      expect(needed(), hash).toBeNull()
      cleanup()
    }
  })

  it('says nothing while the run of the day has not been read', async () => {
    live.state = { ...live.state, runs: {} }
    await open('#/7/1')
    expect(needed()).toBeNull()
  })
})
