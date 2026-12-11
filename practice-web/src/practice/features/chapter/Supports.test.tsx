import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { useState } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Prompt } from '../../chapters/content'
import { GLOSSARY } from '../../../shared/lib/glossary'
import { claude, terminal } from '../terminal/session'
import { Supports, type SupportId } from './Supports'

vi.mock('../terminal/Terminal', () => ({ Terminal: ({ active, quiet }: { active: boolean; quiet?: boolean }) => <div data-testid="shell" data-active={String(active)} data-quiet={String(quiet === true)} /> }))

afterEach(() => {
  cleanup()
  terminal.state.set({ phase: 'starting', exitCode: null, message: null })
  terminal.mode.set('claude')
  claude.status.set('starting')
})

const optional: Prompt = { use: 'optional', text: 'Run python3 -m premarket run practice and show me the rows.' }

/** The supports with their own state, as the page holds it. */
function Page({ start = null, prompts = [], lead }: { start?: SupportId | null; prompts?: Prompt[]; lead?: boolean }) {
  const [open, setOpen] = useState<SupportId | null>(start)
  return <Supports open={open} onOpen={setOpen} prompts={prompts} words={GLOSSARY.slice(0, 2)} sits={<p>The system around this task</p>} lead={lead} />
}

const buttons = () => within(screen.getByRole('heading', { name: 'Supports' }).closest('section')!).getAllByRole('button').filter((b) => b.hasAttribute('aria-expanded'))
const names = () => buttons().map((b) => b.textContent)
/** One of the three buttons of the supports: the terminal panel has buttons of its own. */
const button = (name: RegExp) => buttons().find((b) => name.test(b.textContent ?? ''))!

describe('the supports', () => {
  it('are three quiet buttons under a heading, closed until asked', () => {
    terminal.state.set({ phase: 'running', exitCode: null, message: null })
    claude.status.set('ready')
    render(<Page />)
    expect(screen.getByRole('heading', { level: 2, name: 'Supports' })).toBeTruthy()
    expect(names()).toEqual(['Terminal · Claude Code ready', 'Dictionary', 'Where this sits'])
    expect(buttons().map((b) => b.getAttribute('aria-expanded'))).toEqual(['false', 'false', 'false'])
    expect(screen.queryByRole('region', { name: 'Dictionary' })).toBeNull()
    expect(screen.queryByRole('region', { name: 'Where this sits' })).toBeNull()
    expect(screen.queryByText('The system around this task')).toBeNull()
  })

  it('opens one panel at a time, and closes the open one with the same button', () => {
    render(<Page />)
    fireEvent.click(button(/^Dictionary/))
    expect(button(/^Dictionary/).getAttribute('aria-expanded')).toBe('true')
    expect(screen.getByRole('region', { name: 'Dictionary' })).toBeTruthy()
    fireEvent.click(button(/^Where this sits/))
    expect(button(/^Dictionary/).getAttribute('aria-expanded')).toBe('false')
    expect(button(/^Where this sits/).getAttribute('aria-expanded')).toBe('true')
    expect(screen.queryByRole('region', { name: 'Dictionary' })).toBeNull()
    expect(screen.getByText('The system around this task')).toBeTruthy()
    fireEvent.click(button(/^Terminal/))
    expect(screen.queryByText('The system around this task')).toBeNull()
    expect(buttons().filter((b) => b.getAttribute('aria-expanded') === 'true')).toHaveLength(1)
    fireEvent.click(button(/^Terminal/))
    expect(buttons().every((b) => b.getAttribute('aria-expanded') === 'false')).toBe(true)
  })

  it('points each button at its panel', () => {
    render(<Page start="dictionary" />)
    expect(button(/^Dictionary/).getAttribute('aria-controls')).toBe('support-dictionary')
    expect(document.getElementById('support-dictionary')).not.toBeNull()
    expect(button(/^Terminal/).getAttribute('aria-controls')).toBe('support-claude')
    expect(document.getElementById('support-claude')).not.toBeNull()
  })

  it('moves the keyboard into the panel when it opens', () => {
    render(<Page />)
    fireEvent.click(button(/^Dictionary/))
    expect(document.activeElement).toBe(screen.getByRole('region', { name: 'Dictionary' }))
    fireEvent.click(button(/^Where this sits/))
    expect(document.activeElement).toBe(screen.getByRole('region', { name: 'Where this sits' }))
    fireEvent.click(button(/^Terminal/))
    expect(document.activeElement).toBe(document.getElementById('support-claude'))
  })
})

describe('the terminal panel', () => {
  it('keeps the terminal alive while it is closed, and tells it when it is showing', () => {
    render(<Page />)
    expect(screen.getByTestId('shell')).toBeTruthy()   // mounted, though hidden: its session keeps running
    expect(document.getElementById('support-claude')!.hasAttribute('hidden')).toBe(true)
    expect(screen.getByTestId('shell').getAttribute('data-active')).toBe('false')
    fireEvent.click(button(/^Terminal/))
    expect(document.getElementById('support-claude')!.hasAttribute('hidden')).toBe(false)
    expect(screen.getByTestId('shell').getAttribute('data-active')).toBe('true')
    fireEvent.click(button(/^Dictionary/))
    expect(document.getElementById('support-claude')!.hasAttribute('hidden')).toBe(true)
    expect(screen.getByTestId('shell')).toBeTruthy()
  })

  it('holds the terminal panel under the supports and nowhere else on the page', () => {
    render(<Page start="claude" />)
    const panel = document.getElementById('support-claude')!
    expect(panel.contains(screen.getByRole('region', { name: 'Claude Code' }))).toBe(true)
    expect(document.querySelectorAll('[data-testid="shell"]')).toHaveLength(1)
  })

  it('says in a few words who is in the terminal and how it is doing, on the button, while the panel is closed', () => {
    terminal.state.set({ phase: 'running', exitCode: null, message: null })
    render(<Page />)
    for (const [status, words] of [['ready', 'ready'], ['question', 'has a question'], ['login', 'not signed in']] as const) {
      act(() => claude.status.set(status))
      expect(button(/^Terminal/).textContent).toBe(`Terminal · Claude Code ${words}`)
    }
    act(() => claude.status.set('login'))
    expect(button(/^Terminal/).getAttribute('data-tone')).toBe('wait')
    act(() => claude.status.set('ready'))
    expect(button(/^Terminal/).getAttribute('data-tone')).toBe('ok')
  })

  it('has the prompts that are not the control, each with its label, above the terminal', () => {
    render(<Page start="claude" prompts={[optional, { use: 'build', text: 'Another prompt.' }]} />)
    const panel = within(document.getElementById('support-claude')!)
    expect(panel.getByText(optional.text)).toBeTruthy()
    expect(panel.getByText('Optional, with Claude Code')).toBeTruthy()
    expect(panel.getByText('Build it with Claude Code')).toBeTruthy()
    expect(panel.getAllByRole('button', { name: /^Copy prompt/ })).toHaveLength(2)
  })

  it('has no prompt block when the task has none besides its control', () => {
    render(<Page start="claude" />)
    expect(document.querySelector('.support-prompts')).toBeNull()
  })
})

describe('the dictionary and where this sits', () => {
  it('lists each word with its plain meaning, from the glossary', () => {
    render(<Page start="dictionary" />)
    const panel = within(screen.getByRole('region', { name: 'Dictionary' }))
    expect(panel.getAllByRole('term').map((t) => t.textContent)).toEqual(['Missing evidence', 'Discrepancy'])
    expect(panel.getByText(GLOSSARY[0]!.meaning)).toBeTruthy()
  })

  it('says so when no word of this page needs explaining', () => {
    render(<Supports open="dictionary" onOpen={() => undefined} prompts={[]} words={[]} sits={null} />)
    expect(screen.getByText('No word on this page needs explaining.')).toBeTruthy()
  })
})

/** The supports of a task Claude Code does: the terminal is the block, and the other two are quiet links beside the heading. */
describe('the supports of a task Claude Code does', () => {
  const heading = () => screen.getByRole('heading', { level: 2, name: /^Claude's reasoning/ })
  const links = () => within(heading().closest('section')!).getAllByRole('button').filter((b) => b.hasAttribute('aria-expanded'))
  const link = (name: RegExp) => links().find((b) => name.test(b.textContent ?? ''))!

  it('reads Claude\'s reasoning and how Claude Code is doing, in place of Supports', () => {
    terminal.state.set({ phase: 'running', exitCode: null, message: null })
    claude.status.set('ready')
    render(<Page lead />)
    expect(heading().textContent).toBe("Claude's reasoning · Claude Code ready")
    expect(screen.queryByRole('heading', { level: 2, name: 'Supports' })).toBeNull()
  })

  it('follows how Claude Code is doing in the heading', () => {
    terminal.state.set({ phase: 'running', exitCode: null, message: null })
    render(<Page lead />)
    for (const [status, words] of [['ready', 'Claude Code ready'], ['question', 'Claude Code has a question'], ['login', 'Claude Code not signed in']] as const) {
      act(() => claude.status.set(status))
      expect(heading().textContent).toBe(`Claude's reasoning · ${words}`)
    }
    act(() => terminal.state.set({ phase: 'exited', exitCode: null, message: null }))
    expect(heading().textContent).toBe("Claude's reasoning · Claude Code stopped")
  })

  it('has Dictionary and Where this sits as two quiet links, each with aria-expanded, closed until asked, and no button for the terminal', () => {
    render(<Page lead />)
    expect(links().map((b) => b.textContent)).toEqual(['Dictionary', 'Where this sits'])
    expect(links().every((b) => b.classList.contains('quiet-link'))).toBe(true)
    expect(links().map((b) => b.getAttribute('aria-expanded'))).toEqual(['false', 'false'])
    expect(screen.queryByRole('region', { name: 'Dictionary' })).toBeNull()
    expect(screen.queryByRole('region', { name: 'Where this sits' })).toBeNull()
    expect(screen.queryByText('The system around this task')).toBeNull()
    expect(heading().closest('section')!.querySelector('.support-btn')).toBeNull()
  })

  it('shows the terminal panel, active, with nothing to open and no way to hide it', () => {
    render(<Page lead />)
    const panel = document.getElementById('support-claude')!
    expect(panel.hasAttribute('hidden')).toBe(false)
    expect(panel.contains(screen.getByRole('region', { name: 'Claude Code' }))).toBe(true)
    expect(screen.getByTestId('shell').getAttribute('data-active')).toBe('true')
    fireEvent.click(link(/^Dictionary/))
    fireEvent.click(link(/^Where this sits/))
    expect(panel.hasAttribute('hidden')).toBe(false)
    expect(screen.getByTestId('shell').getAttribute('data-active')).toBe('true')
    fireEvent.click(link(/^Where this sits/))
    expect(screen.getByTestId('shell').getAttribute('data-active')).toBe('true')
  })

  it('shows the terminal while the supports are not asked for anything, as it is on a page that opens with it', () => {
    render(<Page lead start="claude" />)
    expect(document.getElementById('support-claude')!.hasAttribute('hidden')).toBe(false)
    expect(links().map((b) => b.getAttribute('aria-expanded'))).toEqual(['false', 'false'])   // the links stand for what they open, and the terminal is not one of them
  })

  it('opens one of the links at a time, and closes the open one with the same link', () => {
    render(<Page lead />)
    fireEvent.click(link(/^Dictionary/))
    expect(link(/^Dictionary/).getAttribute('aria-expanded')).toBe('true')
    expect(screen.getByRole('region', { name: 'Dictionary' })).toBeTruthy()
    fireEvent.click(link(/^Where this sits/))
    expect(link(/^Dictionary/).getAttribute('aria-expanded')).toBe('false')
    expect(link(/^Where this sits/).getAttribute('aria-expanded')).toBe('true')
    expect(screen.queryByRole('region', { name: 'Dictionary' })).toBeNull()
    expect(screen.getByText('The system around this task')).toBeTruthy()
    fireEvent.click(link(/^Where this sits/))
    expect(links().every((b) => b.getAttribute('aria-expanded') === 'false')).toBe(true)
    expect(screen.queryByText('The system around this task')).toBeNull()
  })

  it('opens the panel of a link below the terminal, and moves the keyboard into it', () => {
    render(<Page lead />)
    fireEvent.click(link(/^Dictionary/))
    const dictionary = screen.getByRole('region', { name: 'Dictionary' })
    expect(document.activeElement).toBe(dictionary)
    expect(document.getElementById('support-claude')!.compareDocumentPosition(dictionary) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    expect(within(dictionary).getAllByRole('term').map((t) => t.textContent)).toEqual(['Missing evidence', 'Discrepancy'])
  })

  it('still shows the prompts that are not the control, above the terminal', () => {
    render(<Page lead prompts={[optional]} />)
    const panel = within(document.getElementById('support-claude')!)
    expect(panel.getByText(optional.text)).toBeTruthy()
    expect(panel.getByRole('region', { name: 'Claude Code' })).toBeTruthy()
  })
})

describe('the supports of a task Claude Code does not do', () => {
  it('say Supports, with three buttons and the terminal hidden until asked, as they do without the prop', () => {
    for (const lead of [undefined, false]) {
      render(<Page lead={lead} />)
      expect(screen.getByRole('heading', { level: 2, name: 'Supports' })).toBeTruthy()
      expect(screen.queryByRole('heading', { level: 2, name: /^Claude's reasoning/ })).toBeNull()
      expect(names()).toEqual(['Terminal · Claude Code starting', 'Dictionary', 'Where this sits'])
      expect(document.getElementById('support-claude')!.hasAttribute('hidden')).toBe(true)
      expect(screen.getByTestId('shell').getAttribute('data-active')).toBe('false')
      cleanup()
    }
  })
})

/** jsdom has no scrollIntoView: a stub on the prototype tells which element the page brought into view. */
describe('arriving at the supports', () => {
  const scrollIntoView = vi.fn()
  beforeEach(() => {
    scrollIntoView.mockClear()
    Element.prototype.scrollIntoView = scrollIntoView
  })
  afterEach(() => {
    delete (Element.prototype as { scrollIntoView?: unknown }).scrollIntoView
  })
  const scrolledTo = () => scrollIntoView.mock.contexts

  it('moves neither the keyboard nor the page to the terminal of a task Claude Code does, when the page opens with it', () => {
    render(<Page lead start="claude" />)
    expect(document.activeElement).toBe(document.body)
    expect(scrollIntoView).not.toHaveBeenCalled()
  })

  it('tells the terminal to stay quiet on a task Claude Code does, so that it does not take the keyboard, and not on another task', () => {
    render(<Page lead />)
    expect(screen.getByTestId('shell').getAttribute('data-quiet')).toBe('true')
    cleanup()
    render(<Page />)
    expect(screen.getByTestId('shell').getAttribute('data-quiet')).toBe('false')
    cleanup()
    render(<Page lead={false} start="claude" />)
    expect(screen.getByTestId('shell').getAttribute('data-quiet')).toBe('false')
  })

  it('moves the keyboard to Dictionary and to Where this sits and brings each into view, on a task Claude Code does', () => {
    render(<Page lead />)
    fireEvent.click(screen.getByRole('button', { name: 'Dictionary' }))
    const dictionary = screen.getByRole('region', { name: 'Dictionary' })
    expect(document.activeElement).toBe(dictionary)
    expect(scrolledTo()).toEqual([dictionary])
    fireEvent.click(screen.getByRole('button', { name: 'Where this sits' }))
    const sits = screen.getByRole('region', { name: 'Where this sits' })
    expect(document.activeElement).toBe(sits)
    expect(scrolledTo()).toEqual([dictionary, sits])
    expect(scrollIntoView).toHaveBeenLastCalledWith({ block: 'nearest' })
  })

  it('moves the keyboard to the terminal and brings it into view when it is opened on a task Claude Code does not do', () => {
    render(<Page />)
    expect(scrollIntoView).not.toHaveBeenCalled()
    fireEvent.click(button(/^Terminal/))
    const panel = document.getElementById('support-claude')!
    expect(document.activeElement).toBe(panel)
    expect(scrolledTo()).toEqual([panel])
  })

  it('moves the keyboard to the terminal and brings it into view when the page of a task Claude Code does not do opens with it', () => {
    render(<Page start="claude" />)
    const panel = document.getElementById('support-claude')!
    expect(document.activeElement).toBe(panel)
    expect(scrolledTo()).toEqual([panel])
  })
})
