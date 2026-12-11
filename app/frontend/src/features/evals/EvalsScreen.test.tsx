import { act, fireEvent, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { evalsScreen, REFUSED_EVALS } from './test/evalsScreen'
import { openApp } from '../../test/open'
import { part } from '../../test/parts'
import { LATE_MS, tick } from '../../test/time'
import { aScore, anEvals } from './test/answers'

const SCORED = /^This day was scored at/
const asked = (page: ReturnType<typeof evalsScreen>) => page.server.asked().filter((one) => one.includes('/api/evals'))

describe('the Evals screen', () => {
  it('is the screen of the Evals tab, titled Evals', async () => {
    evalsScreen(anEvals())
    expect(await screen.findByRole('heading', { level: 1, name: 'Evals' })).toBeTruthy()
    expect(await screen.findByText(SCORED)).toBeTruthy()
    expect(screen.getByRole('link', { name: 'Evals' }).getAttribute('aria-current')).toBe('page')
  })

  it('reads the evals of the day the address names, once', async () => {
    const page = evalsScreen(anEvals(), { search: '?day=best_case' })
    await screen.findByText(SCORED)
    expect(asked(page)).toEqual(['GET /api/evals?day=best_case'])
  })

  it('asks for no day when the address names none: the server then means the day the desk opened on', async () => {
    const page = evalsScreen(anEvals())
    await screen.findByText(SCORED)
    expect(asked(page)).toEqual(['GET /api/evals'])
  })

  it('says the time the day was scored at, in UTC as the scorer wrote it', async () => {
    evalsScreen(anEvals({ score: aScore({ at: '2026-12-01T22:00:00Z' }) }))
    expect(await screen.findByText('This day was scored at 2026-12-01 22:00:00Z.')).toBeTruthy()
  })

  it('keeps the grader\'s marks out of the first sentence: they are advice', async () => {
    evalsScreen(anEvals())
    const first = await screen.findByText(SCORED)
    expect(first.hasAttribute('data-first-answer')).toBe(true)
    expect(first.textContent).not.toMatch(/grader|mark/i)
  })
})

describe('Evals: a reading that failed', () => {
  it('says the evals did not load, with the server\'s sentence, and reads again on request', async () => {
    let answer: object = REFUSED_EVALS
    openApp({ hash: '/evals', answers: { 'GET /api/evals': () => answer } })
    const alert = await screen.findByRole('alert')
    expect(alert.textContent).toContain('The evals did not load')
    expect(alert.textContent).toContain('The evals could not be read.')
    expect(screen.getByRole('heading', { level: 1, name: 'Evals' })).toBeTruthy()
    answer = { json: anEvals() }
    fireEvent.click(screen.getByRole('button', { name: 'Try again' }))
    expect(await screen.findByText(SCORED)).toBeTruthy()
  })

  it('keeps what it read when a later reading fails, and says so', async () => {
    let answer: object = { json: anEvals() }
    const page = openApp({ hash: '/evals', answers: { 'GET /api/evals': () => answer } })
    await screen.findByText(SCORED)
    answer = REFUSED_EVALS
    await act(() => page.client.invalidateQueries({ queryKey: ['desk'] }))
    expect((await screen.findByRole('alert')).textContent).toContain('The evals could not be read again: The evals could not be read.')
    expect(part('Score').getByRole('row', { name: /^Findings with the right state/ })).toBeTruthy()
  })
})

describe('Evals: a reading that comes late', () => {
  beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
  afterEach(() => vi.useRealTimers())

  it('says it is reading, and then says whether the day was scored, in one sentence', async () => {
    openApp({ hash: '/evals', answers: { 'GET /api/evals': { json: anEvals(), delayMs: LATE_MS } } })
    expect(await screen.findByText('Reading The evals.')).toBeTruthy()
    expect(screen.queryByText(SCORED)).toBeNull()
    await tick(LATE_MS)
    expect(await screen.findByText(SCORED)).toBeTruthy()
    expect(screen.queryByText('Reading The evals.')).toBeNull()
  })
})
