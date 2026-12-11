import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../../../shared/api'
import { ApiError } from '../../../shared/api/errors'
import { lastName, rememberName } from '../../state/name'
import { ResetButton } from './ResetButton'

vi.mock('../../../shared/api', () => ({ api: { resetPreview: vi.fn(), resetWorkshop: vi.fn() } }))
// A reset made on another page reaches this one from the server, through the live connection. The test holds whoever listens for it.
const elsewhere = vi.hoisted(() => ({ listeners: new Set<() => void>() }))
vi.mock('../../state/live', async (original) => ({
  ...(await original<typeof import('../../state/live')>()),
  listenReset: (listener: () => void) => {
    elsewhere.listeners.add(listener)
    return () => { elsewhere.listeners.delete(listener) }
  },
}))

const PREVIEW = { replaces: ['config/thresholds.json', 'config/routing.json'], removes: ['runs/practice', 'feedback/practice'] }
const FOUND = 'It puts back config/thresholds.json, config/routing.json and removes runs/practice, feedback/practice.'
const IN_GENERAL = 'It removes every run, answer, limit and decision.'
const READING = 'Reading what a reset removes.'
const ASKED = 'Press again to reset'
/** The name a reset is done under in these tests: the last one typed in the app, as its other forms keep it. */
const NAME = 'Ana Silva'
const NO_NAME = 'Type your name. A decision always needs a person.'

let reload: ReturnType<typeof vi.fn>
let location: { hash: string; reload: ReturnType<typeof vi.fn> }
let dialogs: ReturnType<typeof vi.spyOn>[]

beforeEach(() => {
  // The second press counts by the clock, so the clock is the test's own.
  vi.useFakeTimers()
  // A reset is done under a person's name. Most tests have one typed already, in another form of the app.
  sessionStorage.setItem('pm-name', NAME)
  vi.mocked(api.resetPreview).mockResolvedValue(PREVIEW)
  vi.mocked(api.resetWorkshop).mockResolvedValue({})
  // The page reloads itself after a reset, which a test cannot let it do.
  reload = vi.fn()
  location = { hash: '#/3/1', reload }
  vi.stubGlobal('location', location)
  dialogs = [vi.spyOn(window, 'confirm'), vi.spyOn(window, 'alert'), vi.spyOn(window, 'prompt')]
})
afterEach(() => {
  cleanup()
  vi.useRealTimers()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
  vi.clearAllMocks()
  sessionStorage.clear()
  localStorage.clear()
})

const button = () => screen.getByRole('button', { name: /^(Reset|Press again to reset|Resetting)$/ })
const note = () => screen.queryByRole('status')?.textContent
/** Nobody has typed a name in this browser session. */
const nobody = () => sessionStorage.removeItem('pm-name')
const field = () => screen.queryByLabelText('Your name') as HTMLInputElement | null
/** What the name field holds is replaced, as by typing. */
const type = (name: string) => act(async () => { fireEvent.change(field()!, { target: { value: name } }) })
/** Enter in the name field: its form is submitted. */
const enter = () => act(async () => { fireEvent.submit(field()!.closest('form')!) })
/** What the page says is wrong with the name, if it says so. */
const problem = () => screen.queryByRole('alert')?.textContent
/** One press, with the promises it starts let to finish. No time passes. */
const press = () => act(async () => { fireEvent.click(button()) })
/** Time passes, with the promises it lets finish. */
const wait = (ms: number) => act(async () => { await vi.advanceTimersByTimeAsync(ms) })
/** The first press, and the second that goes by before the second press counts, when the server has answered. */
const ask = async () => {
  await press()
  await wait(1000)
}
/** A server that takes its time to say what a reset removes: `answer` and `fail` are its two ways to end. */
function slowPreview() {
  let answer: (found: typeof PREVIEW) => void = () => undefined
  let fail: (error: Error) => void = () => undefined
  vi.mocked(api.resetPreview).mockImplementation(() => new Promise((resolve, reject) => {
    answer = resolve
    fail = reject
  }))
  return { answer: (found = PREVIEW) => act(async () => { answer(found) }), fail: () => act(async () => { fail(new Error('down')) }) }
}

describe('the first press', () => {
  it('is the word Reset, with nothing said, until it is pressed', () => {
    render(<ResetButton />)
    expect(button().textContent).toBe('Reset')
    expect(note()).toBeUndefined()
    expect(api.resetPreview).not.toHaveBeenCalled()
  })

  it('asks the server what the reset would do, and says it is reading that, still under the word Reset, until the second press counts', async () => {
    render(<ResetButton />)
    await press()
    expect(api.resetPreview).toHaveBeenCalledTimes(1)
    expect(button().textContent).toBe('Reset')
    expect(button().hasAttribute('data-asking')).toBe(false)
    expect(note()).toBe(READING)
    await wait(999)
    expect(button().textContent).toBe('Reset')
    expect(button().hasAttribute('data-asking')).toBe(false)
    expect(note()).toBe(READING)
  })

  it('then asks for a second press in its label, and says in one sentence what the server found', async () => {
    render(<ResetButton />)
    await ask()
    expect(api.resetPreview).toHaveBeenCalledTimes(1)
    expect(button().textContent).toBe(ASKED)
    expect(button().getAttribute('data-asking')).toBe('true')
    expect(note()).toBe(FOUND)
  })

  it('calls nothing else: it does not reset, and it leaves the page where it is', async () => {
    render(<ResetButton />)
    await press()
    expect(api.resetWorkshop).not.toHaveBeenCalled()
    expect(reload).not.toHaveBeenCalled()
    expect(location.hash).toBe('#/3/1')
    await wait(1000)   // nor when the second press has come to count
    expect(api.resetWorkshop).not.toHaveBeenCalled()
    expect(reload).not.toHaveBeenCalled()
    expect(location.hash).toBe('#/3/1')
  })

  it('names the record of calls and blocks when the server says it goes too, and that the new one begins with the person\'s name', async () => {
    vi.mocked(api.resetPreview).mockResolvedValue({ replaces: ['config/thresholds.json'], removes: ['runs/'], record: ['runs/.activity.jsonl'] })
    render(<ResetButton />)
    await ask()
    expect(note()).toBe('It puts back config/thresholds.json and removes runs/. The record of calls and blocks so far (runs/.activity.jsonl) goes too: the new one begins with your name.')
    cleanup()
    vi.mocked(api.resetPreview).mockResolvedValue({ replaces: [], removes: [], record: [] })
    render(<ResetButton />)
    await ask()
    expect(note()).toBe('Nothing has changed since the start, so it changes nothing.')   // no record yet: nothing to name
  })

  it('says what it puts back when it removes nothing, and what it removes when it puts back nothing', async () => {
    vi.mocked(api.resetPreview).mockResolvedValue({ replaces: ['config/thresholds.json'], removes: [] })
    render(<ResetButton />)
    await ask()
    expect(note()).toBe('It puts back config/thresholds.json.')
    cleanup()
    vi.mocked(api.resetPreview).mockResolvedValue({ replaces: [], removes: ['runs/practice'] })
    render(<ResetButton />)
    await ask()
    expect(note()).toBe('It removes runs/practice.')
  })

  it('says it changes nothing when nothing has changed since the start', async () => {
    vi.mocked(api.resetPreview).mockResolvedValue({ replaces: [], removes: [] })
    render(<ResetButton />)
    await ask()
    expect(note()).toBe('Nothing has changed since the start, so it changes nothing.')
    expect(button().textContent).toBe(ASKED)
  })
})

describe('when the second press counts', () => {
  it('does not reset on a double click: of two presses with no time between them, the second does nothing', async () => {
    render(<ResetButton />)
    fireEvent.click(button())
    fireEvent.click(button())   // the server has not had the time to answer
    await wait(0)
    expect(api.resetWorkshop).not.toHaveBeenCalled()
    expect(reload).not.toHaveBeenCalled()
    expect(location.hash).toBe('#/3/1')
    expect(api.resetPreview).toHaveBeenCalledTimes(1)   // the two were one first press
    expect(button().textContent).toBe('Reset')
    expect(note()).toBe(READING)
    await wait(1000)
    expect(button().textContent).toBe(ASKED)
    expect(api.resetWorkshop).not.toHaveBeenCalled()
  })

  it('does not reset on a press in the same moment as the first, even when the server has answered already', async () => {
    render(<ResetButton />)
    await press()   // the server's answer is in
    await press()
    await press()
    expect(api.resetWorkshop).not.toHaveBeenCalled()
    expect(reload).not.toHaveBeenCalled()
    expect(api.resetPreview).toHaveBeenCalledTimes(1)
    expect(button().textContent).toBe('Reset')
    expect(note()).toBe(READING)
  })

  it('does not reset on a press 999 ms after the first, and resets on one a second after it, once the server has answered', async () => {
    render(<ResetButton />)
    await press()
    await wait(999)
    await press()
    expect(api.resetWorkshop).not.toHaveBeenCalled()
    expect(button().textContent).toBe('Reset')
    await wait(1)
    expect(button().textContent).toBe(ASKED)
    await press()
    expect(api.resetWorkshop).toHaveBeenCalledTimes(1)
    expect(api.resetWorkshop).toHaveBeenCalledWith(NAME)
    expect(reload).toHaveBeenCalledTimes(1)
  })

  it('waits for the server when it takes longer than a second: the second press counts once its answer is in', async () => {
    const server = slowPreview()
    render(<ResetButton />)
    await press()
    await wait(2000)
    expect(button().textContent).toBe('Reset')
    expect(note()).toBe(READING)
    await press()
    expect(api.resetWorkshop).not.toHaveBeenCalled()
    await server.answer()
    expect(button().textContent).toBe(ASKED)
    expect(note()).toBe(FOUND)
    await press()
    expect(api.resetWorkshop).toHaveBeenCalledTimes(1)
  })

  it('does not count a press before a second has passed, however fast the server answers', async () => {
    const server = slowPreview()
    render(<ResetButton />)
    await press()
    await wait(300)
    await server.answer()
    expect(button().textContent).toBe('Reset')
    expect(note()).toBe(READING)
    await press()
    expect(api.resetWorkshop).not.toHaveBeenCalled()
    await wait(700)
    expect(button().textContent).toBe(ASKED)
    expect(note()).toBe(FOUND)
  })

  it('counts the second press three seconds after the first when the server never answers, and says in general what a reset removes', async () => {
    vi.mocked(api.resetPreview).mockImplementation(() => new Promise(() => undefined))
    render(<ResetButton />)
    await press()
    await wait(2999)
    expect(button().textContent).toBe('Reset')
    expect(note()).toBe(READING)
    await press()
    expect(api.resetWorkshop).not.toHaveBeenCalled()
    await wait(1)
    expect(button().textContent).toBe(ASKED)
    expect(button().getAttribute('data-asking')).toBe('true')
    expect(note()).toBe(IN_GENERAL)
    await press()
    expect(api.resetWorkshop).toHaveBeenCalledTimes(1)
    expect(reload).toHaveBeenCalledTimes(1)
  })

  it('counts the second press a second after the first when the server cannot say, with the same general sentence', async () => {
    vi.mocked(api.resetPreview).mockRejectedValue(new Error('down'))
    render(<ResetButton />)
    await press()
    expect(note()).toBe(READING)
    await wait(999)
    expect(button().textContent).toBe('Reset')
    expect(note()).toBe(READING)
    await press()
    expect(api.resetWorkshop).not.toHaveBeenCalled()
    await wait(1)
    expect(button().textContent).toBe(ASKED)
    expect(note()).toBe(IN_GENERAL)
    await press()
    expect(api.resetWorkshop).toHaveBeenCalledTimes(1)
  })

  it('counts the second press as soon as a slow server fails, with the general sentence', async () => {
    const server = slowPreview()
    render(<ResetButton />)
    await press()
    await wait(2000)
    expect(button().textContent).toBe('Reset')
    await server.fail()
    expect(button().textContent).toBe(ASKED)
    expect(note()).toBe(IN_GENERAL)
  })
})

describe('the second press', () => {
  it('resets the workshop, once, sets the address to the first step and reloads the page', async () => {
    render(<ResetButton />)
    await ask()
    await press()
    expect(api.resetWorkshop).toHaveBeenCalledTimes(1)
    expect(api.resetWorkshop).toHaveBeenCalledWith(NAME)   // under the name of the person who pressed
    expect(location.hash).toBe('#/0/1')
    expect(reload).toHaveBeenCalledTimes(1)
  })

  it('says it is resetting, and cannot be pressed again, while the server works', async () => {
    let finish: (v: unknown) => void = () => undefined
    vi.mocked(api.resetWorkshop).mockImplementation(() => new Promise((resolve) => { finish = resolve }))
    render(<ResetButton />)
    await ask()
    await press()
    expect(button().textContent).toBe('Resetting')
    expect((button() as HTMLButtonElement).disabled).toBe(true)
    expect(reload).not.toHaveBeenCalled()   // not before the server has said it is done
    expect(location.hash).toBe('#/3/1')
    await act(async () => { finish({}) })
    expect(reload).toHaveBeenCalledTimes(1)
    expect(api.resetWorkshop).toHaveBeenCalledTimes(1)
    expect(api.resetWorkshop).toHaveBeenCalledWith(NAME)
  })

  it('forgets where each exercise began, so that the exercises start again from nothing', async () => {
    sessionStorage.setItem('pm-since-1.1', '40')
    sessionStorage.setItem('pm-since-6.3', '52')
    render(<ResetButton />)
    await ask()
    expect(sessionStorage.getItem('pm-since-1.1')).toBe('40')   // not by the first press
    await press()
    expect(api.resetWorkshop).toHaveBeenCalledWith(NAME)
    expect(sessionStorage.getItem('pm-since-1.1')).toBeNull()
    expect(sessionStorage.getItem('pm-since-6.3')).toBeNull()
    expect(sessionStorage.getItem('pm-name')).toBe(NAME)   // the name is the person's, not an exercise's
  })

  it('removes the notes written in this browser and the marks of the exercises, and leaves everything else that is kept', async () => {
    localStorage.setItem('pm-note-1.2', 'The feed was late, not wrong.')
    localStorage.setItem('pm-note-7.1', 'Ask who owns the limit.')
    localStorage.setItem('pm-side-rail', 'hidden')
    localStorage.setItem('pm-terminal-mode', 'shell')
    sessionStorage.setItem('pm-since-1.1', '40')
    sessionStorage.setItem('pm-since-5.1', '52')
    render(<ResetButton />)
    await ask()
    expect(localStorage.getItem('pm-note-1.2')).toBe('The feed was late, not wrong.')   // not by the first press
    await press()
    expect(api.resetWorkshop).toHaveBeenCalledTimes(1)
    expect(localStorage.getItem('pm-note-1.2')).toBeNull()
    expect(localStorage.getItem('pm-note-7.1')).toBeNull()
    expect(sessionStorage.getItem('pm-since-1.1')).toBeNull()
    expect(sessionStorage.getItem('pm-since-5.1')).toBeNull()
    expect(localStorage.getItem('pm-side-rail')).toBe('hidden')
    expect(localStorage.getItem('pm-terminal-mode')).toBe('shell')
    expect(sessionStorage.getItem('pm-name')).toBe(NAME)
  })
})

describe('the twelve seconds', () => {
  it('puts the button back when the second press does not come in twelve seconds, and the sentence with it', async () => {
    render(<ResetButton />)
    await ask()
    expect(button().textContent).toBe(ASKED)
    await wait(10999)
    expect(button().textContent).toBe(ASKED)
    expect(note()).toBeDefined()
    await wait(1)
    expect(button().textContent).toBe('Reset')
    expect(button().hasAttribute('data-asking')).toBe(false)
    expect(note()).toBeUndefined()
    expect(api.resetWorkshop).not.toHaveBeenCalled()
  })

  it('asks again from the start after that: the next press is a first press, and resets nothing', async () => {
    render(<ResetButton />)
    await press()
    await wait(12000)
    await press()
    expect(api.resetPreview).toHaveBeenCalledTimes(2)
    expect(button().textContent).toBe('Reset')
    expect(note()).toBe(READING)
    await press()   // and a press in the same moment does not count: the second it waits is counted again
    expect(api.resetWorkshop).not.toHaveBeenCalled()
    await wait(1000)
    expect(button().textContent).toBe(ASKED)
    expect(note()).toBe(FOUND)
    expect(api.resetWorkshop).not.toHaveBeenCalled()
    expect(reload).not.toHaveBeenCalled()
  })

  it('counts the twelve seconds from the first press, and a second press at eleven seconds still resets', async () => {
    render(<ResetButton />)
    await press()
    await wait(11000)
    await press()
    expect(api.resetWorkshop).toHaveBeenCalledTimes(1)
    expect(api.resetWorkshop).toHaveBeenCalledWith(NAME)
  })
})

describe('when the server refuses', () => {
  const refuse = (sentence: string) => vi.mocked(api.resetWorkshop).mockRejectedValue(new ApiError(409, 'agents_working', sentence))

  it('shows the server\'s sentence, puts the label back to Reset, and does not leave the page', async () => {
    refuse('The agents are working on practice. Wait until they finish, then reset.')
    render(<ResetButton />)
    await ask()
    await press()
    expect(api.resetWorkshop).toHaveBeenCalledTimes(1)
    expect(api.resetWorkshop).toHaveBeenCalledWith(NAME)
    expect(note()).toBe('The agents are working on practice. Wait until they finish, then reset.')
    expect(button().textContent).toBe('Reset')
    expect((button() as HTMLButtonElement).disabled).toBe(false)
    expect(reload).not.toHaveBeenCalled()
    expect(location.hash).toBe('#/3/1')
  })

  it('keeps where each exercise began when the reset did not happen', async () => {
    refuse('The agents are working on practice.')
    sessionStorage.setItem('pm-since-1.1', '40')
    render(<ResetButton />)
    await ask()
    await press()
    expect(api.resetWorkshop).toHaveBeenCalledTimes(1)
    expect(sessionStorage.getItem('pm-since-1.1')).toBe('40')
  })

  it('keeps the notes written in this browser when the reset did not happen', async () => {
    refuse('The agents are working on practice.')
    localStorage.setItem('pm-note-1.2', 'The feed was late, not wrong.')
    render(<ResetButton />)
    await ask()
    await press()
    expect(api.resetWorkshop).toHaveBeenCalledTimes(1)
    expect(localStorage.getItem('pm-note-1.2')).toBe('The feed was late, not wrong.')
  })

  it('shows the sentence of a server that will not reset without a name, and forgets nothing', async () => {
    vi.mocked(api.resetWorkshop).mockRejectedValue(new ApiError(400, 'name_needed', 'A reset needs the name of the person who does it. Nothing was reset.'))
    sessionStorage.setItem('pm-since-1.1', '40')
    localStorage.setItem('pm-note-1.2', 'The feed was late, not wrong.')
    render(<ResetButton />)
    await ask()
    await press()
    expect(api.resetWorkshop).toHaveBeenCalledTimes(1)
    expect(api.resetWorkshop).toHaveBeenCalledWith(NAME)
    expect(note()).toBe('A reset needs the name of the person who does it. Nothing was reset.')
    expect(button().textContent).toBe('Reset')
    expect((button() as HTMLButtonElement).disabled).toBe(false)
    expect(sessionStorage.getItem('pm-since-1.1')).toBe('40')
    expect(localStorage.getItem('pm-note-1.2')).toBe('The feed was late, not wrong.')
    expect(sessionStorage.getItem('pm-name')).toBe(NAME)
    expect(reload).not.toHaveBeenCalled()
    expect(location.hash).toBe('#/3/1')
  })

  it('takes the sentence away on the next press, and asks again from the start', async () => {
    refuse('The agents are working on practice.')
    render(<ResetButton />)
    await ask()
    await press()
    expect(note()).toBe('The agents are working on practice.')
    await press()
    expect(note()).toBe(READING)
    expect(button().textContent).toBe('Reset')
    await wait(1000)
    expect(note()).toBe(FOUND)
    expect(api.resetWorkshop).toHaveBeenCalledTimes(1)   // that press was a first press
    expect(button().textContent).toBe(ASKED)
  })

  it('says a plain sentence for an error with no sentence of its own, and never a trace', async () => {
    vi.mocked(api.resetWorkshop).mockRejectedValue(new ApiError(500, 'internal', 'Traceback (most recent call last):\n  File "server.py", line 10'))
    render(<ResetButton />)
    await ask()
    await press()
    expect(note()).toBe('The server hit a problem. Try again in a moment.')
  })
})

describe('the name the reset is recorded under', () => {
  const RECORDED = 'The reset is recorded under your name.'

  it('is not asked for before the first press', () => {
    render(<ResetButton />)
    expect(field()).toBeNull()
    expect(screen.queryByText(RECORDED)).toBeNull()
    expect(problem()).toBeUndefined()
  })

  it('is asked for with the sentence from the first press on, in the field the app\'s other forms have, with what it is for under it', async () => {
    render(<ResetButton />)
    await press()
    expect(note()).toBe(READING)   // the sentence is said by itself: the field is not part of it
    expect(field()!.getAttribute('placeholder')).toBe('First and last name')
    expect(field()!.getAttribute('aria-invalid')).toBe('false')
    expect(screen.getByText(RECORDED)).toBeTruthy()
    expect(problem()).toBeUndefined()
    await wait(1000)
    expect(note()).toBe(FOUND)
    expect(field()).not.toBeNull()
    expect(screen.getByText(RECORDED)).toBeTruthy()
  })

  it('starts with the last name typed in the app, and empty when none was typed', async () => {
    render(<ResetButton />)
    await press()
    expect(field()!.value).toBe(NAME)
    cleanup()
    nobody()
    render(<ResetButton />)
    await press()
    expect(field()!.value).toBe('')
  })

  it('starts with the last name typed in the app when it was typed in another form after the bar was drawn', async () => {
    nobody()
    render(<ResetButton />)   // the bar is drawn once, when the app opens
    act(() => rememberName('Ben Okoye'))   // a form of a chapter keeps the name typed into it
    await press()
    expect(field()!.value).toBe('Ben Okoye')
    await wait(1000)
    await press()
    expect(api.resetWorkshop).toHaveBeenCalledWith('Ben Okoye')
  })

  it('is not asked for once the twelve seconds have passed', async () => {
    render(<ResetButton />)
    await ask()
    await wait(11000)
    expect(field()).toBeNull()
    expect(screen.queryByText(RECORDED)).toBeNull()
    expect(note()).toBeUndefined()
  })

  it('holds the second press back when no name is typed: nothing is reset, the page says why, and the field is marked', async () => {
    nobody()
    render(<ResetButton />)
    await ask()
    expect(problem()).toBeUndefined()   // not before it is pressed
    await press()
    expect(api.resetWorkshop).not.toHaveBeenCalled()
    expect(reload).not.toHaveBeenCalled()
    expect(location.hash).toBe('#/3/1')
    expect(problem()).toBe(NO_NAME)
    expect(field()!.getAttribute('aria-invalid')).toBe('true')
    expect(button().textContent).toBe(ASKED)   // it goes on asking
    expect((button() as HTMLButtonElement).disabled).toBe(false)
    expect(note()).toBe(FOUND)
  })

  it.each([
    ['only blanks', '   ', NO_NAME],
    ['one letter', 'A', 'Type your full name.'],
    ['the words of the label', 'Your name', 'Type your own name, not the hint.'],
    ['the word NAME', 'NAME', 'Type your own name, not the hint.'],
    ['the words of the hint in the field', 'First and last name', 'Type your own name, not the hint.'],
  ])('holds it back the same way for %s, with the sentence of that fault', async (_, typed, sentence) => {
    nobody()
    render(<ResetButton />)
    await ask()
    await type(typed)
    expect(problem()).toBeUndefined()
    await press()
    expect(api.resetWorkshop).not.toHaveBeenCalled()
    expect(reload).not.toHaveBeenCalled()
    expect(problem()).toBe(sentence)
    expect(field()!.getAttribute('aria-invalid')).toBe('true')
    expect(button().textContent).toBe(ASKED)
  })

  it('forgets nothing of what the exercises kept when it holds the press back', async () => {
    nobody()
    sessionStorage.setItem('pm-since-1.1', '40')
    localStorage.setItem('pm-note-1.2', 'The feed was late, not wrong.')
    render(<ResetButton />)
    await ask()
    await press()
    expect(problem()).toBe(NO_NAME)
    expect(sessionStorage.getItem('pm-since-1.1')).toBe('40')
    expect(localStorage.getItem('pm-note-1.2')).toBe('The feed was late, not wrong.')
  })

  it('does not say what is wrong with the name at a press that does not count: one too soon after the first', async () => {
    nobody()
    render(<ResetButton />)
    await press()
    await press()
    await wait(999)
    await press()
    expect(problem()).toBeUndefined()
    expect(field()!.getAttribute('aria-invalid')).toBe('false')
  })

  it('takes the fault away as soon as a name is typed, and resets under that name, trimmed, at the next press', async () => {
    nobody()
    render(<ResetButton />)
    await ask()
    await press()
    expect(problem()).toBe(NO_NAME)
    await type('  Ana Silva  ')
    expect(problem()).toBeUndefined()
    expect(field()!.getAttribute('aria-invalid')).toBe('false')
    expect(api.resetWorkshop).not.toHaveBeenCalled()   // typing is not pressing
    await press()
    expect(api.resetWorkshop).toHaveBeenCalledTimes(1)
    expect(api.resetWorkshop).toHaveBeenCalledWith('Ana Silva')
    expect(location.hash).toBe('#/0/1')
    expect(reload).toHaveBeenCalledTimes(1)
  })

  it('resets under the name as it stands in the field when the one it started with was changed', async () => {
    render(<ResetButton />)
    await ask()
    await type('Ben Okoye')
    await press()
    expect(api.resetWorkshop).toHaveBeenCalledTimes(1)
    expect(api.resetWorkshop).toHaveBeenCalledWith('Ben Okoye')
  })

  it('remembers a name typed there for the other forms of the app', async () => {
    nobody()
    render(<ResetButton />)
    await ask()
    await type('Ben Okoye')
    expect(lastName()).toBe('Ben Okoye')
    expect(sessionStorage.getItem('pm-name')).toBe('Ben Okoye')
  })

  it('does not say what was wrong with the name at the first press of a later round', async () => {
    nobody()
    render(<ResetButton />)
    await ask()
    await press()
    expect(problem()).toBe(NO_NAME)
    await wait(12000)   // the second press did not come
    expect(problem()).toBeUndefined()
    await ask()
    expect(field()!.value).toBe('')
    expect(problem()).toBeUndefined()
    expect(field()!.getAttribute('aria-invalid')).toBe('false')
  })
})

describe('Enter in the name field', () => {
  it('does what a press of the button does: it resets under the name', async () => {
    render(<ResetButton />)
    await ask()
    await enter()
    expect(api.resetWorkshop).toHaveBeenCalledTimes(1)
    expect(api.resetWorkshop).toHaveBeenCalledWith(NAME)
    expect(location.hash).toBe('#/0/1')
    expect(reload).toHaveBeenCalledTimes(1)
  })

  it('is ignored before the second press counts', async () => {
    render(<ResetButton />)
    await press()
    await enter()
    await wait(999)
    await enter()
    expect(api.resetWorkshop).not.toHaveBeenCalled()
    expect(api.resetPreview).toHaveBeenCalledTimes(1)   // nor is it a first press of its own
    expect(note()).toBe(READING)
    await wait(1)
    await enter()
    expect(api.resetWorkshop).toHaveBeenCalledTimes(1)
    expect(api.resetWorkshop).toHaveBeenCalledWith(NAME)
  })

  it('says what is wrong with the name, and resets nothing, as the button does', async () => {
    nobody()
    render(<ResetButton />)
    await ask()
    await enter()
    expect(api.resetWorkshop).not.toHaveBeenCalled()
    expect(problem()).toBe(NO_NAME)
    expect(field()!.getAttribute('aria-invalid')).toBe('true')
    await type('Ana Silva')
    await enter()
    expect(api.resetWorkshop).toHaveBeenCalledTimes(1)
    expect(api.resetWorkshop).toHaveBeenCalledWith('Ana Silva')
  })

  it('does not ask the server a second time while it works on the reset, as the button cannot be pressed then', async () => {
    let finish: (v: unknown) => void = () => undefined
    vi.mocked(api.resetWorkshop).mockImplementation(() => new Promise((resolve) => { finish = resolve }))
    render(<ResetButton />)
    await ask()
    await enter()
    expect(button().textContent).toBe('Resetting')
    await enter()   // Enter a second time, before the server has answered
    expect(api.resetWorkshop).toHaveBeenCalledTimes(1)
    await act(async () => { finish({}) })
    expect(api.resetWorkshop).toHaveBeenCalledTimes(1)
    expect(reload).toHaveBeenCalledTimes(1)
  })
})

describe('the twelve seconds and the name', () => {
  it('start again with every change of the name: a press eleven seconds after the last letter still resets, though more than twelve after the first press', async () => {
    nobody()
    render(<ResetButton />)
    await ask()          // 1 s after the first press
    await wait(9000)     // 10 s
    await type('Ana')
    await wait(9000)     // 19 s: the twelve seconds of the first press are long over
    expect(button().textContent).toBe(ASKED)
    expect(field()!.value).toBe('Ana')
    await type('Ana Silva')
    await wait(11000)    // 30 s, eleven after the last letter
    expect(button().textContent).toBe(ASKED)
    await press()
    expect(api.resetWorkshop).toHaveBeenCalledTimes(1)
    expect(api.resetWorkshop).toHaveBeenCalledWith('Ana Silva')
  })

  it('end twelve seconds after the last letter: the button says Reset, and the name field is gone', async () => {
    nobody()
    render(<ResetButton />)
    await ask()
    await wait(5000)
    await type('Ana Silva')
    await wait(11999)
    expect(button().textContent).toBe(ASKED)
    expect(field()).not.toBeNull()
    await wait(1)
    expect(button().textContent).toBe('Reset')
    expect(field()).toBeNull()
    expect(note()).toBeUndefined()
    expect(api.resetWorkshop).not.toHaveBeenCalled()
    expect(lastName()).toBe('Ana Silva')   // the name typed is kept all the same
  })
})

describe('a reset made on another page of the app', () => {
  /** The server says the app was reset. */
  const resetElsewhere = () => act(async () => { elsewhere.listeners.forEach((heard) => heard()) })

  it('starts this page again too, with no name typed here: the marks and the notes are forgotten, the address is the first step and the page reloads, with nothing asked of the server', async () => {
    nobody()   // hearing of a reset needs no name: the other page gave one
    sessionStorage.setItem('pm-since-1.1', '40')
    localStorage.setItem('pm-note-1.2', 'The feed was late, not wrong.')
    localStorage.setItem('pm-side-rail', 'hidden')
    render(<ResetButton />)
    expect(reload).not.toHaveBeenCalled()
    await resetElsewhere()
    expect(sessionStorage.getItem('pm-since-1.1')).toBeNull()
    expect(localStorage.getItem('pm-note-1.2')).toBeNull()
    expect(localStorage.getItem('pm-side-rail')).toBe('hidden')
    expect(field()).toBeNull()   // and no name is asked for
    expect(problem()).toBeUndefined()
    expect(location.hash).toBe('#/0/1')
    expect(reload).toHaveBeenCalledTimes(1)
    expect(api.resetWorkshop).not.toHaveBeenCalled()   // the other page did that
    expect(api.resetPreview).not.toHaveBeenCalled()
  })

  it('is not listened for once the button has left the page', async () => {
    nobody()
    const page = render(<ResetButton />)
    expect(elsewhere.listeners.size).toBe(1)
    page.unmount()
    expect(elsewhere.listeners.size).toBe(0)
    sessionStorage.setItem('pm-since-1.1', '40')
    await resetElsewhere()
    expect(reload).not.toHaveBeenCalled()
    expect(sessionStorage.getItem('pm-since-1.1')).toBe('40')
  })
})

describe('no dialog of the browser', () => {
  it('asks twice in the button itself, and opens no confirm, alert or prompt, on either press or on a refusal', async () => {
    render(<ResetButton />)
    await ask()
    await press()
    expect(api.resetWorkshop).toHaveBeenCalledTimes(1)
    cleanup()
    vi.mocked(api.resetWorkshop).mockRejectedValue(new ApiError(409, 'agents_working', 'The agents are working.'))
    render(<ResetButton />)
    await ask()
    await press()
    expect(api.resetWorkshop).toHaveBeenCalledTimes(2)
    for (const dialog of dialogs) expect(dialog).not.toHaveBeenCalled()
  })
})
