import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { terminal } from '../terminal/session'
import { PromptBox } from './PromptBox'

afterEach(() => {
  cleanup()
  terminal.mode.set('claude')
})

const prompt = { use: 'optional' as const, text: 'Read runs/handover.md and tell me in plain words what to add.' }
const HINT = 'Copy it, then paste it into the terminal below.'

describe('a prompt box', () => {
  it('says under the prompt what to do with it and where, naming no other window, before anything is copied', () => {
    render(<PromptBox prompt={prompt} />)
    expect(screen.getByText(prompt.text)).toBeTruthy()
    expect(screen.getByText('Optional, with Claude Code')).toBeTruthy()
    expect(screen.getByText(HINT)).toBeTruthy()
    expect(document.body.textContent).not.toMatch(/VS Code/)
  })

  it('says it again for every box of a task, one line under each', () => {
    render(<><PromptBox prompt={prompt} /><PromptBox prompt={{ use: 'optional', text: 'Another prompt.' }} /></>)
    expect(screen.getAllByText(HINT)).toHaveLength(2)
  })

  it('says Copied in the same line once it is copied, and puts the copy on the clipboard', async () => {
    const write = vi.fn(async () => undefined)
    Object.defineProperty(navigator, 'clipboard', { value: { writeText: write }, configurable: true })
    render(<PromptBox prompt={prompt} />)
    await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Copy prompt: Optional, with Claude Code' })) })
    expect(write).toHaveBeenCalledWith(prompt.text)
    expect(screen.getByText('Copied. Paste it into the terminal below.')).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Copy prompt: Optional, with Claude Code' }).textContent).toBe('Copied')
  })

  it('says to switch the terminal when it is a plain shell, so the prompt is not pasted into a shell', async () => {
    Object.defineProperty(navigator, 'clipboard', { value: { writeText: vi.fn(async () => undefined) }, configurable: true })
    terminal.mode.set('shell')
    render(<PromptBox prompt={prompt} />)
    await act(async () => { fireEvent.click(screen.getByRole('button', { name: /^Copy prompt/ })) })
    expect(screen.getByText('Copied. The terminal is a plain shell: switch it to Claude Code, then paste it there.')).toBeTruthy()
    expect(document.body.textContent).not.toMatch(/VS Code/)
  })
})
