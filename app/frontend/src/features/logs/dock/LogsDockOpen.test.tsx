import { fireEvent, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { aLive, aLiveLine } from '../../../test/live'
import { aLogs, MORNING } from '../../../test/logRows'
import { dialogNamed, fieldsOf } from '../../../test/parts'
import { beside, dock, findLines, liveReads, NARROW, pageDrawn, waitForDock } from './test/dockPage'

afterEach(() => vi.unstubAllGlobals())

const APPROVED = 'Approved the draft to ATI.'
/** The key the server gives the desk line and the row of the day's log that says the same thing. */
const KEY = 'd988'
const DESK = aLive({ lines: [aLiveLine({ id: KEY, source: 'desk', who: 'Ana Ruiz', at: '2026-11-04T07:56:00Z', text: APPROVED, ref: KEY })] })
const TIMELINE = MORNING.map((row) => (row.text === APPROVED ? { ...row, ref: KEY } : row))

describe('the Logs sidebar opens a line in the panel on the right', () => {
  it('opens the line\'s detail in the shared panel beside the page, with who and when, from the row the day\'s log holds for it', async () => {
    beside(DESK, { answers: { 'GET /api/logs': { json: aLogs({ timeline: TIMELINE }) } } })
    await waitForDock()
    fireEvent.click(await (await findLines()).findByRole('button', { name: APPROVED }))
    const panel = await dialogNamed(APPROVED)
    expect(screen.getByRole('dialog', { name: APPROVED }).classList.contains('side')).toBe(true)
    await vi.waitFor(() => expect(fieldsOf(panel)).toMatchObject({ When: '07:56:00', Who: 'Ana Ruiz' }))
  })
})

describe('the Logs sidebar collapses and opens by a plain button', () => {
  it('starts open from 1280 px wide, and a collapsed one reads nothing', async () => {
    const wide = beside(DESK)
    await waitForDock()
    await findLines()
    expect(dock().getByRole('button', { name: 'Hide the logs' })).toBeTruthy()
    expect(liveReads(wide)).toHaveLength(1)
  })

  it('starts collapsed in a window narrower than 1280 px, says how to open it, and does not ask the server for the log', async () => {
    const page = beside(DESK, { width: NARROW })
    await waitForDock()
    expect(dock().getByRole('button', { name: 'Show the logs' })).toBeTruthy()
    expect(dock().queryByRole('log')).toBeNull()
    await pageDrawn()
    expect(liveReads(page)).toEqual([])
  })

  it('opens from collapsed and collapses again, the one button keeping the keyboard where it was', async () => {
    beside(DESK, { width: NARROW })
    await waitForDock()
    const toggle = dock().getByRole('button', { name: 'Show the logs' })
    expect(toggle.getAttribute('type')).toBe('button')
    expect(toggle.tabIndex).toBe(0)
    toggle.focus()
    fireEvent.click(toggle)
    await dock().findByRole('log', { name: 'Live log' })
    expect(dock().getByRole('button', { name: 'Hide the logs' })).toBe(toggle)
    expect(document.activeElement).toBe(toggle)
    fireEvent.click(toggle)
    expect(dock().queryByRole('log')).toBeNull()
    expect(dock().getByRole('button', { name: 'Show the logs' })).toBe(toggle)
    expect(toggle.hasAttribute('aria-expanded')).toBe(false)
    expect(document.activeElement).toBe(toggle)
  })
})
