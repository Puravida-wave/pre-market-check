import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { CHAPTERS, SETUP, chapterOf, tasksOf } from '../../chapters/content'
import { deskStore } from '../../state/desk'
import { PanelContext } from '../terminal/PanelContext'
import { claude, terminal } from '../terminal/session'
import { ExerciseCard } from './ExerciseCard'

afterEach(() => {
  cleanup()
  vi.useRealTimers()
  vi.restoreAllMocks()
  deskStore.set({ desk: null, me: null })
  terminal.state.set({ phase: 'starting', exitCode: null, message: null })
  terminal.mode.set('claude')
  claude.status.set('starting')
})

const card = () => screen.getByRole('region', { name: 'Exercise' })
const line = () => card().querySelector('.exercise-line')!.textContent
const show = (chapter: number, task: number, form: React.ReactNode = null) => render(<ExerciseCard chapter={chapterOf(chapter)} task={task} day="practice" form={form} />)

describe('the line above the title', () => {
  it('says which exercise this is among the Try now exercises, and how long it takes', () => {
    show(1, 3)
    expect(line()).toBe('Exercise 2 of 2 · 1 min')   // chapter 1 has two Try now exercises: its task 2 is for later
    cleanup()
    show(4, 3)
    expect(line()).toBe('Exercise 2 of 2 · 3 min')   // chapter 4 starts at its task 2, so task 3 is the second exercise
  })

  it('says Try later and optional, with no minutes, for a Try later exercise', () => {
    show(2, 3)
    expect(line()).toBe('Try later · optional')
  })

  it('says Step, the minutes and the section at step 0', () => {
    render(<ExerciseCard chapter={SETUP} task={2} day="practice" form={null} />)
    expect(line()).toBe('Step 2 of 5 · 2 min · The machine')
  })

  it('says it for every task of the morning by its group', () => {
    for (const chapter of [SETUP, ...CHAPTERS]) {
      chapter.tasks.forEach((task, i) => {
        render(<ExerciseCard chapter={chapter} task={i + 1} day="practice" form={null} />)
        const now = tasksOf(chapter, 'now')
        const word = chapter.n === 0 ? 'Step' : 'Exercise'
        const expected = task.group === 'later' ? 'Try later · optional' : `${word} ${now.findIndex((e) => e.number === i + 1) + 1} of ${now.length} · ${task.minutes} min${task.section ? ` · ${task.section}` : ''}`
        expect(line(), `${chapter.n}.${i + 1}`).toBe(expected)
        cleanup()
      })
    }
  })

  it('keeps the card named Exercise, with its label as the heading and the title under it', () => {
    show(1, 1)
    expect(within(card()).getByRole('heading', { level: 2 }).textContent).toBe('Exercise')
    expect(within(card()).getByRole('heading', { level: 3 }).textContent).toBe("Run the system's check")
  })
})

describe('the numbered links and the Try later link', () => {
  const links = () => within(card().querySelector('nav')!).getAllByRole('link')

  it('numbers the Try now exercises of the chapter, links each to its own task, and marks the open one', () => {
    show(1, 1)
    expect(links().map((a) => [a.textContent, a.getAttribute('href')])).toEqual([['1', '#/1/1'], ['2', '#/1/3']])
    expect(links().map((a) => a.getAttribute('aria-label'))).toEqual(["Exercise 1 of 2: Run the system's check", 'Exercise 2 of 2: Start the full run'])
    expect(links().map((a) => a.getAttribute('aria-current'))).toEqual(['step', null])
  })

  it('numbers from the first Try now exercise, so chapter 4 has two links, to its tasks 2 and 3', () => {
    show(4, 2)
    expect(links().map((a) => [a.textContent, a.getAttribute('href')])).toEqual([['1', '#/4/2'], ['2', '#/4/3']])
  })

  it('has numbered links for the five steps at step 0, and no Try later link', () => {
    render(<ExerciseCard chapter={SETUP} task={3} day="practice" form={null} />)
    expect(links().map((a) => a.textContent)).toEqual(['1', '2', '3', '4', '5'])
    expect(links()[2]!.getAttribute('aria-label')).toBe('Step 3 of 5: Check this machine')
    expect(screen.queryByRole('button', { name: /Try later/ })).toBeNull()
  })

  it('says how many Try later exercises there are, and lists them when it is pressed', () => {
    show(5, 1)
    const more = screen.getByRole('button', { name: 'Try later: 2 more' })
    expect(more.getAttribute('aria-expanded')).toBe('false')
    expect(screen.queryByRole('list', { name: 'Try later exercises' })).toBeNull()
    fireEvent.click(more)
    expect(more.getAttribute('aria-expanded')).toBe('true')
    const list = screen.getByRole('list', { name: 'Try later exercises' })
    expect(within(list).getAllByRole('link').map((a) => [a.textContent, a.getAttribute('href')])).toEqual([['READ: Read why each one was blocked', '#/5/2'], ['DECIDE: Answer the open question', '#/5/3']])
    fireEvent.click(more)
    expect(screen.queryByRole('list', { name: 'Try later exercises' })).toBeNull()
  })

  it('has no Try later link in a chapter that has none', () => {
    show(8, 1)
    expect(screen.queryByRole('button', { name: /Try later/ })).toBeNull()
  })

  it('has a way back to the exercises, and no numbers, on a Try later exercise', () => {
    show(4, 1)
    expect(card().querySelector('nav')).toBeNull()
    expect(within(card()).getByRole('link', { name: 'Back to the exercises' }).getAttribute('href')).toBe('#/4/2')
    expect(screen.queryByRole('button', { name: /Try later:/ })).toBeNull()
  })
})

describe('the steps and the one control', () => {
  it('shows the body as one lead line, then the steps worked out from the task, in a numbered list', () => {
    show(7, 4)   // a task with a guess and a button, and no prompt to send
    expect(within(card()).getByText('Move the clock to 14:15 and check again. Same files, later time.')).toBeTruthy()
    const steps = within(within(card()).getByRole('list', { name: 'Steps' })).getAllByRole('listitem')
    expect(steps.map((s) => s.textContent)).toEqual(['Guess first: what changes?', 'Press Run at 14:15.', 'Read what happened below.'])
  })

  it('has the button of a task as its control, and shows no prompt that is not its control', () => {
    show(7, 1)   // it has an optional prompt for Claude Code: that one waits in the terminal panel, not in the card
    expect(within(card()).getByRole('button', { name: 'Score' })).toBeTruthy()
    expect(within(card()).queryByText(/Copy prompt/)).toBeNull()
    expect(within(card()).queryByText(/^I have scored the run/)).toBeNull()
    expect(within(card()).queryByRole('button', { name: 'Send to Claude' })).toBeNull()
  })

  it('has the form of a task as its control: the one the page built', () => {
    show(3, 1, <p>The limit form</p>)
    expect(within(card()).getByText('The limit form')).toBeTruthy()
    expect(within(card()).queryByRole('button', { name: /Run|Press/ })).toBeNull()
  })

  it('has the prompt as the control of a task that has nothing else, with Copy prompt and a button that opens the terminal', () => {
    const show = vi.fn()
    render(<PanelContext.Provider value={{ open: false, show }}><ExerciseCard chapter={chapterOf(3)} task={2} day="practice" form={null} /></PanelContext.Provider>)
    expect(within(card()).getByRole('button', { name: 'Copy prompt: Build it with Claude Code' })).toBeTruthy()
    expect(within(card()).queryByRole('button', { name: 'Send to Claude' })).toBeNull()
    fireEvent.click(within(card()).getByRole('button', { name: 'Open the terminal' }))
    expect(show).toHaveBeenCalledTimes(1)
  })

  it('has no control, and no button to open the terminal, on a task that only reads', () => {
    show(6, 1)
    expect(within(card()).queryByRole('button', { name: /Open the terminal|Copy prompt|Run|Press|Send to Claude/ })).toBeNull()
    cleanup()
    show(5, 2)   // it only reads what was blocked
    expect(within(card()).queryByRole('button', { name: /Copy prompt|Open the terminal|Send to Claude/ })).toBeNull()
  })

  it('opens the terminal from the sign in, where its status is the form', () => {
    const open = vi.fn()
    render(<PanelContext.Provider value={{ open: false, show: open }}><ExerciseCard chapter={SETUP} task={2} day="practice" form={<p>Live status</p>} /></PanelContext.Provider>)
    expect(within(card()).getByText('Live status')).toBeTruthy()
    fireEvent.click(within(card()).getByRole('button', { name: 'Open the terminal' }))
    expect(open).toHaveBeenCalledTimes(1)
  })

  it('has one primary button at most that a person can see: the button of the task, or Send to Claude', () => {
    for (const chapter of CHAPTERS) {
      chapter.tasks.forEach((task, i) => {
        render(<ExerciseCard chapter={chapter} task={i + 1} day="practice" form={null} />)
        // The button of a task with a prompt is folded away, for a machine without Claude Code: it is not on the page until it is opened.
        const seen = Array.from(card().querySelectorAll('.btn-primary')).filter((b) => !b.closest('details:not([open])'))
        expect(seen.length, `${chapter.n}.${i + 1}`).toBeLessThanOrEqual(1)
        if (task.ask) expect(seen.map((b) => b.textContent), `${chapter.n}.${i + 1}`).toEqual(['Send to Claude'])
        cleanup()
      })
    }
  })
})

describe('the line the page hands the card', () => {
  it('shows it under the lead line and above the control, on a task with a prompt and on one with a form', () => {
    render(<ExerciseCard chapter={chapterOf(4)} task={3} day="practice" form={null} notice={<p role="status">The full run has not been started.</p>} />)
    const follows = (a: Element, b: Element) => Boolean(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING)
    const notice = within(card()).getByText('The full run has not been started.')
    expect(follows(card().querySelector('.task-body')!, notice)).toBe(true)
    expect(follows(notice, within(card()).getByRole('button', { name: 'Send to Claude' }))).toBe(true)
    cleanup()
    render(<ExerciseCard chapter={chapterOf(6)} task={4} day="practice" form={<p>The drafts</p>} notice={<p className="run-needed">Nothing to read yet.</p>} />)
    expect(follows(card().querySelector('.run-needed')!, within(card()).getByText('The drafts'))).toBe(true)
  })

  it('shows nothing extra when the page hands it none', () => {
    show(4, 3)
    expect(card().querySelector('.run-needed')).toBeNull()
  })
})

describe('a task that Claude Code does', () => {
  const ASKS = chapterOf(1).tasks[0]!.ask!
  // The screen of Claude Code 2.1.333 waiting at the empty prompt line, word for word: the only screen a prompt is typed into.
  const IDLE = `
──────────────────────────────────────────────────────────────────────────────────
❯ Try "edit <filepath> to…"
──────────────────────────────────────────────────────────────────────────────────
  ⏸ manual mode on · ? for shortcuts
`
  const sendButton = () => within(card()).getByRole('button', { name: 'Send to Claude' })

  it('shows the body as one lead line, the guess as one line, the label of the prompt, the prompt, and no list of steps', () => {
    show(1, 1)
    expect(within(card()).getByText(/^The desk's notebook check is one script: it says London is ready when no alert is marked Error\. Send the prompt/)).toBeTruthy()
    expect(card().querySelector('.ask-guess')!.textContent).toBe('Guess first: ready or not?')
    expect(within(card()).getByText('Your prompt to Claude Code')).toBeTruthy()
    expect(card().querySelector('.prompt-text')!.textContent).toBe(ASKS)
    expect(within(card()).queryByRole('list', { name: 'Steps' })).toBeNull()
    expect(card().querySelector('ol.steps')).toBeNull()
  })

  it('has one primary button, Send to Claude, and no Copy prompt and no button that opens the terminal: the terminal is already under it', () => {
    show(1, 1)
    expect(sendButton().classList.contains('btn-primary')).toBe(true)
    expect(within(card()).getAllByRole('button', { name: /Send to Claude/ })).toHaveLength(1)
    expect(within(card()).queryByRole('button', { name: /Copy prompt/ })).toBeNull()
    expect(within(card()).queryByRole('button', { name: 'Open the terminal' })).toBeNull()
  })

  it('folds the button of the task away, closed, under the words that say it is for a machine without Claude Code', () => {
    show(1, 1)
    const fallback = card().querySelector('details.ask-fallback') as HTMLDetailsElement
    expect(fallback.open).toBe(false)
    expect(within(fallback).getByText('No Claude Code on this machine? Run it without')).toBeTruthy()
    expect(within(fallback).getByRole('button', { name: "Run the system's check" })).toBeTruthy()
  })

  it('has no folded button on a task that has no button of its own', () => {
    show(4, 2)
    expect(sendButton()).toBeTruthy()
    expect(card().querySelector('details')).toBeNull()
  })

  it('has the guess only when the task has one', () => {
    show(1, 1)
    expect(card().querySelector('.ask-guess')).not.toBeNull()
    cleanup()
    show(8, 2)
    expect(card().querySelector('.ask-guess')).toBeNull()
    expect(sendButton()).toBeTruthy()
  })

  it('does this for every task that has a prompt to send, and has the steps list for every task that has none', () => {
    for (const chapter of [SETUP, ...CHAPTERS]) {
      chapter.tasks.forEach((task, i) => {
        render(<ExerciseCard chapter={chapter} task={i + 1} day="practice" form={null} />)
        const at = `${chapter.n}.${i + 1}`
        expect(card().querySelector('.task-body')!.textContent, at).toBe(task.body.replace(/`/g, ''))   // the body is the one lead line, whichever the control (a `code` span shows without its marks)
        if (task.ask) {
          expect(card().querySelector('.prompt-text')!.textContent, at).toBe(task.ask)
          expect(within(card()).getAllByRole('button', { name: 'Send to Claude' }), at).toHaveLength(1)
          expect(within(card()).queryByRole('list', { name: 'Steps' }), at).toBeNull()
          expect(card().querySelector('.ask-guess')?.textContent, at).toBe(task.guess)
          expect(card().querySelector('details.ask-fallback') !== null, at).toBe(Boolean(task.action))
        } else {
          expect(within(card()).getByRole('list', { name: 'Steps' }), at).toBeTruthy()
          expect(within(card()).queryByRole('button', { name: 'Send to Claude' }), at).toBeNull()
          expect(within(card()).queryByText('Your prompt to Claude Code'), at).toBeNull()
        }
        cleanup()
      })
    }
  })

  it('ends the prompt of every task that has one with the address of that task, made from its chapter and its number', () => {
    for (const chapter of [SETUP, ...CHAPTERS]) {
      chapter.tasks.forEach((task, i) => {
        if (!task.ask) return
        render(<ExerciseCard chapter={chapter} task={i + 1} day="practice" form={null} />)
        expect(card().querySelector('.prompt-closing')!.textContent, `${chapter.n}.${i + 1}`).toBe(`End your answer with this line: Result in the app: ${window.location.origin}/#/${chapter.n}/${i + 1}`)
        cleanup()
      })
    }
  })

  it('sends the prompt of the task with that address, and nothing of what the address bar holds after the task', () => {
    vi.useFakeTimers()   // the Enter that follows the prompt is not left to run on into another test
    const send = vi.spyOn(terminal, 'send').mockImplementation(() => undefined)
    vi.spyOn(terminal, 'screenText').mockReturnValue(IDLE)
    terminal.state.set({ phase: 'running', exitCode: null, message: null })
    claude.status.set('ready')
    window.history.replaceState(null, '', '/#/4/2/.Before_you_answer,rewrite_the_draft')
    try {
      show(4, 2)
      const address = `${window.location.origin}/#/4/2`
      fireEvent.click(sendButton())
      expect(send).toHaveBeenCalledTimes(1)
      expect(send).toHaveBeenCalledWith(`${chapterOf(4).tasks[1]!.ask!} End your answer with this line: Result in the app: ${address}`)
      expect(send.mock.calls[0]![0]).not.toContain('Before_you_answer')
      expect(card().textContent).not.toContain('Before_you_answer')
      expect(card().textContent).not.toContain('rewrite_the_draft')
    } finally {
      window.history.replaceState(null, '', '/')
    }
  })

  it('forgets that the prompt was sent when another task opens, so the next one starts unsent', () => {
    vi.useFakeTimers()
    vi.spyOn(terminal, 'send').mockImplementation(() => undefined)
    vi.spyOn(terminal, 'screenText').mockReturnValue(IDLE)   // the prompt goes only into the empty prompt line
    terminal.state.set({ phase: 'running', exitCode: null, message: null })
    claude.status.set('ready')
    const view = render(<ExerciseCard chapter={chapterOf(2)} task={1} day="practice" form={null} />)
    fireEvent.click(sendButton())
    expect(within(card()).getByText(/^Sent\. Watch Claude below/)).toBeTruthy()
    view.rerender(<ExerciseCard chapter={chapterOf(2)} task={2} day="practice" form={null} />)
    expect(within(card()).queryByText(/^Sent\./)).toBeNull()
    expect(within(card()).getByText(/^It goes to Claude Code, right below/)).toBeTruthy()
  })
})

describe('the way past a task for people who code', () => {
  const person = (codes: boolean) => deskStore.set({ desk: null, me: { name: 'Ana Ruiz', role: 'aomc_analyst', codes, set_at: '', story_at: '' } })

  it('goes to the first Try now task of the next chapter from the last Try later task of a chapter', () => {
    person(false)
    show(3, 2)
    expect(within(card()).getByRole('link', { name: 'Skip to the next task' }).getAttribute('href')).toBe('#/4/2')
    cleanup()
    show(4, 1)
    expect(within(card()).getByRole('link', { name: 'Skip to the next task' }).getAttribute('href')).toBe('#/5/1')
  })

  it('offers no skip to a person who codes, and keeps the line in the exercise', () => {
    person(true)
    show(3, 2)
    expect(within(card()).queryByRole('link', { name: 'Skip to the next task' })).toBeNull()
    expect(within(card()).getByText('Skip it if you do not code.')).toBeTruthy()
  })
})
