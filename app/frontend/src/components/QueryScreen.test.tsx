import { act, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { usePipeline } from '../api/pipeline'
import { aPipeline } from '../test/answers'
import { pageOver } from '../test/page'
import { LATE_MS, tick } from '../test/time'
import { QueryScreen } from './QueryScreen'

function Probe() {
  const query = usePipeline()
  return (
    <QueryScreen query={query} what="The sources" title="Sources" answer={(pipeline) => pipeline.where}>
      {(pipeline) => <p>{pipeline.one_line}</p>}
    </QueryScreen>
  )
}

const refusal = (message: string) => ({ status: 403, json: { error: { code: 'person_not_saved', message } } })

beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
afterEach(() => vi.useRealTimers())

describe('a screen that reads from the server', () => {
  it('names itself while it reads for the first time, and says in a status region what it reads', async () => {
    const page = pageOver({ 'GET /api/pipeline': { json: aPipeline(), delayMs: LATE_MS } })
    render(<Probe />, { wrapper: page.wrapper })
    expect(screen.getByRole('heading', { level: 1, name: 'Sources' })).toBeTruthy()
    expect(await screen.findByRole('status')).toHaveProperty('textContent', 'Reading The sources.')
    expect(screen.queryByText('Step 12 of 13 waits for a person.')).toBeNull()
    await tick(LATE_MS)
    expect(await screen.findByText('Step 12 of 13 waits for a person.')).toBeTruthy()
  })

  it('shows the server\'s sentence first, then when it was read, then what was read', async () => {
    vi.setSystemTime(Date.UTC(2026, 11, 10, 8, 5, 9))
    const page = pageOver({ 'GET /api/pipeline': { json: aPipeline() } })
    render(<Probe />, { wrapper: page.wrapper })
    const first = await screen.findByText('Step 12 of 13 waits for a person.')
    expect(first.hasAttribute('data-first-answer')).toBe(true)
    expect(screen.getByRole('heading', { level: 1 }).textContent).toBe('Sources')
    expect(screen.getByText('Read at 08:05:09 UTC.')).toBeTruthy()
    expect(screen.queryByText(/^As of/)).toBeNull()
    expect(screen.getByText('Six steps for the checks, five for the agents, then the desk decides.')).toBeTruthy()
  })

  it('says in the server\'s own sentence that it did not load, and reads again when told to', async () => {
    let answer: object = refusal('Only a saved person may look.')
    const page = pageOver({ 'GET /api/pipeline': () => answer })
    render(<Probe />, { wrapper: page.wrapper })
    const alert = await screen.findByRole('alert')
    expect(alert.textContent).toContain('The sources did not load')
    expect(alert.textContent).toContain('Only a saved person may look.')
    answer = { json: aPipeline() }
    fireEvent.click(screen.getByRole('button', { name: 'Try again' }))
    expect(await screen.findByText('Step 12 of 13 waits for a person.')).toBeTruthy()
    expect(screen.queryByRole('alert')).toBeNull()
  })

  it('keeps what it read when a later reading fails, and says so with the server\'s sentence and a way to try again', async () => {
    let answer: object = { json: aPipeline() }
    const page = pageOver({ 'GET /api/pipeline': () => answer })
    render(<Probe />, { wrapper: page.wrapper })
    await screen.findByText('Step 12 of 13 waits for a person.')
    answer = refusal('The day is locked.')
    await act(() => page.client.invalidateQueries({ queryKey: ['desk'] }))
    const alert = await screen.findByRole('alert')
    expect(alert.textContent).toContain('The sources could not be read again: The day is locked. What you see is from the last reading.')
    expect(screen.getByText('Step 12 of 13 waits for a person.')).toBeTruthy()
    answer = { json: aPipeline() }
    fireEvent.click(screen.getByRole('button', { name: 'Try again' }))
    await vi.waitFor(() => expect(screen.queryByRole('alert')).toBeNull())
  })

  it('says it reads again only when that takes long enough to notice, and keeps the last reading on screen meanwhile', async () => {
    let delayMs: number | undefined
    const page = pageOver({ 'GET /api/pipeline': () => ({ json: aPipeline(), delayMs }) })
    render(<Probe />, { wrapper: page.wrapper })
    await screen.findByText('Step 12 of 13 waits for a person.')
    delayMs = 2000
    await act(async () => {
      void page.client.invalidateQueries({ queryKey: ['desk'] })
      await vi.advanceTimersByTimeAsync(100)
    })
    expect(screen.queryByText(/Reading The sources again/)).toBeNull()
    await act(() => vi.advanceTimersByTimeAsync(600))
    const again = screen.getByText('Reading The sources again. What you see is from the last reading.')
    expect(again.parentElement).toBe(screen.getByText('Read at', { exact: false }))
    expect(screen.getByText('Step 12 of 13 waits for a person.')).toBeTruthy()
    await act(() => vi.advanceTimersByTimeAsync(2000))
    expect(screen.queryByText(/Reading The sources again/)).toBeNull()
  })
})
