import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { makeRun, workflow } from '../../test/runState'
import { Timeline } from './Timeline'
import { buildTimeline } from './timelineModel'

afterEach(() => cleanup())

const show = (run = makeRun(), props: Partial<Parameters<typeof Timeline>[0]> = {}) =>
  render(<Timeline groups={buildTimeline(run, workflow)} run={run} day="practice" opened={{}} onToggle={() => undefined} onOpenFile={() => undefined} onReview={() => undefined} {...props} />)

describe('the timeline', () => {
  it('shows a row for every step, with its result and its status', () => {
    show()
    expect(screen.getAllByRole('listitem').length).toBeGreaterThanOrEqual(13)
    expect(screen.getByText('22 files loaded as they arrived')).toBeTruthy()
    expect(screen.getByRole('button', { name: /Check every quote/ }).textContent).toContain('Done')
    expect(screen.getByRole('button', { name: /A person decides/ }).textContent).toContain('Waiting for a person')
  })

  it('opens a waiting step by itself and leaves a finished one closed', () => {
    show()
    expect(screen.getByRole('button', { name: /A person decides/ }).getAttribute('aria-expanded')).toBe('true')
    expect(screen.getByRole('button', { name: /Load the files/ }).getAttribute('aria-expanded')).toBe('false')
  })

  it('lets the person open and close a row, and follows what they chose over the default', () => {
    const onToggle = vi.fn()
    const { rerender } = show(makeRun(), { onToggle })
    fireEvent.click(screen.getByRole('button', { name: /Load the files/ }))
    expect(onToggle).toHaveBeenCalledWith(3, true)
    rerender(<Timeline groups={buildTimeline(makeRun(), workflow)} run={makeRun()} day="practice" opened={{ 12: false, 3: true }} onToggle={onToggle} onOpenFile={() => undefined} onReview={() => undefined} />)
    expect(screen.getByRole('button', { name: /A person decides/ }).getAttribute('aria-expanded')).toBe('false')
    expect(screen.getByRole('button', { name: /Load the files/ }).getAttribute('aria-expanded')).toBe('true')
  })

  it('opens a citation in Files at its line', () => {
    const onOpenFile = vi.fn()
    show(makeRun(), { opened: { 9: true }, onOpenFile })
    fireEvent.click(screen.getAllByRole('button', { name: 'Open borrow_check.csv at line 6' })[0]!)
    expect(onOpenFile).toHaveBeenCalledWith({ file: 'borrow_check.csv', line: 6 })
  })

  it('shows who decided what, and the drafts that still wait', () => {
    show()
    expect(screen.getByText(/approved by Ana Ruiz/)).toBeTruthy()
    expect(screen.getAllByText(/waiting for a person/).length).toBeGreaterThanOrEqual(2)
  })
})
