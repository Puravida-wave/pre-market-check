import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { real } from '../../test/real'
import { HandoverNote } from './HandoverNote'

afterEach(() => cleanup())

describe('the handover note', () => {
  it('is shown exactly as the server wrote it, with the file it was written to', () => {
    render(<HandoverNote handover={real.handover} />)
    expect(screen.getByText('The handover note, as written')).toBeTruthy()
    expect(screen.getByText('runs/handover.md')).toBeTruthy()
    const first = real.handover.text.split('\n')[0]!
    expect(document.querySelector('pre')!.textContent!.startsWith(first)).toBe(true)
    expect(document.querySelector('pre')!.textContent).toContain('Handover')
  })

  it('shows no path of this machine', () => {
    render(<HandoverNote handover={{ ok: true, path: 'runs/handover.md', text: 'Written to /Users/ana/code/premarket-agent/runs/handover.md' }} />)
    expect(document.querySelector('pre')!.textContent).toBe('Written to runs/handover.md')
  })
})
