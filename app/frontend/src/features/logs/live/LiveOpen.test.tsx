import { fireEvent, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { LiveLine } from '../../../api/live'
import { aLive, aLiveLine } from '../../../test/live'
import { aLogs, MORNING } from '../../../test/logRows'
import { dialogNamed, fieldsOf } from '../../../test/parts'
import { findLog, log, openLive, panelSays, waitForLog } from './test/livePage'

beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
afterEach(() => vi.useRealTimers())

const REFUSED = 'Tried to approve the Platform Support draft, and the guard refused.'
const APPROVED = 'Approved the draft to ATI.'

/** The key the server gives a line of the guard's log and a line of the desk log, and the row of the day's log that has the same key. */
const GUARD_REF = 'g4021'
const DESK_REF = 'd988'
const REFS: Record<string, string> = { [REFUSED]: GUARD_REF, [APPROVED]: DESK_REF }
const TIMELINE = MORNING.map((row) => ({ ...row, ref: REFS[row.text] ?? null }))

/** The lines of the live log that the day's log also holds as rows, as the guard's log and the desk log give them, each with its key. */
const GUARD = aLiveLine({ id: GUARD_REF, source: 'guard', tone: 'blocked', who: 'Chief', at: '2026-11-04T07:49:30Z', text: REFUSED, ref: GUARD_REF })
const DESK = aLiveLine({ id: DESK_REF, source: 'desk', who: 'Ana Ruiz', at: '2026-11-04T07:56:00Z', text: APPROVED, ref: DESK_REF })
const OUTPUT = aLiveLine({ id: 'o1', source: 'output', process: 'p7', text: 'Step 3 of 6 is running.' })

const serving = (lines: LiveLine[], timeline = TIMELINE) => openLive({ live: aLive({ lines }), answers: { 'GET /api/logs': { json: aLogs({ timeline }) } } })
const pressed = async (text: string) => fireEvent.click(await (await findLog()).findByRole('button', { name: text }))

describe('a line that has something behind it opens it', () => {
  it('opens the process that printed an output line in the Processes panel', async () => {
    serving([OUTPUT])
    expect(panelSays()).toBe('closed')
    await pressed('Step 3 of 6 is running.')
    expect(panelSays()).toBe('p7')
  })

  it('is plain words, not a button, for a line of a step, an agent, a process or the stop check, which have nothing more to open', async () => {
    const plain = (source: LiveLine['source']) => aLiveLine({ id: source, source, text: `A ${source} line.` })
    serving([plain('step'), plain('agent'), plain('process'), plain('hook')])
    await waitForLog()
    expect(log().queryAllByRole('button')).toEqual([])
    expect(log().getByText('A hook line.')).toBeTruthy()
  })

  it('is a button for a line that carries a key of the day\'s log, the stop check\'s too, and plain words for one that carries none', async () => {
    const keyed = (source: LiveLine['source'], ref: string | null) => aLiveLine({ id: `${source}-${ref}`, source, ref, text: `A ${source} line, key ${ref}.` })
    serving([keyed('guard', 'g1'), keyed('hook', 'g2'), keyed('desk', 'd3'), keyed('guard', null), keyed('desk', null), keyed('hook', null)])
    await waitForLog()
    expect(log().getAllByRole('button').map((button) => button.textContent)).toEqual([
      'A guard line, key g1.', 'A hook line, key g2.', 'A desk line, key d3.',
    ])
  })

  it('is plain words for an output line that names no process', async () => {
    serving([aLiveLine({ source: 'output', process: null, text: 'Printed with no process.' })])
    await waitForLog()
    expect(log().queryAllByRole('button')).toEqual([])
  })

  it('does not say a line is pressed: it opens a panel, it is not a switch', async () => {
    serving([DESK])
    expect((await (await findLog()).findByRole('button', { name: APPROVED })).hasAttribute('aria-pressed')).toBe(false)
  })
})

describe('a guard line and a desk line open the panel of the line on the right', () => {
  it('opens a guard line in the shared panel with who, the action, the target and the guard, from the row the day\'s log holds for it', async () => {
    serving([GUARD])
    await pressed(REFUSED)
    const panel = await dialogNamed(REFUSED)
    expect(screen.getByRole('dialog', { name: REFUSED }).classList.contains('side')).toBe(true)
    await waitFor(() => expect(fieldsOf(panel)).toMatchObject({
      When: '07:49:30', Who: 'Chief', Action: 'approve a draft', Guard: 'Only a named person approves.',
    }))
  })

  it('opens a desk line the same way, and names the line once in the panel: its title is the panel\'s own', async () => {
    serving([DESK])
    await pressed(APPROVED)
    const panel = await dialogNamed(APPROVED)
    await waitFor(() => expect(fieldsOf(panel)).toMatchObject({ When: '07:56:00', Who: 'Ana Ruiz' }))
    expect(panel.getAllByRole('heading', { name: APPROVED })).toHaveLength(1)
  })

  it('reads the day\'s log only when a line is pressed, and not before', async () => {
    const page = serving([GUARD])
    await waitForLog()
    expect(page.server.asked()).not.toContain('GET /api/logs?order=newest')
    await pressed(REFUSED)
    await dialogNamed(REFUSED)
    expect(page.server.asked()).toContain('GET /api/logs?order=newest')
  })

  it('finds the row by the key the line carries, not by its time and words: a row that says the same at the same time is not the line\'s', async () => {
    const refused = TIMELINE.find((row) => row.ref === GUARD_REF)
    if (refused === undefined || refused.detail === null) throw new Error('The morning holds the refused call, with its detail.')
    const twin = { ...refused, ref: 'g1', detail: { ...refused.detail, action: 'a look-alike' } }
    serving([GUARD], [twin, ...TIMELINE])
    await pressed(REFUSED)
    const panel = await dialogNamed(REFUSED)
    await waitFor(() => expect(fieldsOf(panel)).toMatchObject({ Action: 'approve a draft', Guard: 'Only a named person approves.' }))
  })

  it('says when and who from the line itself, and that the log holds no more of it, when no row of the log has its key', async () => {
    serving([aLiveLine({ id: 'g2', source: 'guard', who: 'Chief', at: '2026-11-04T08:00:00Z', text: 'A call no row of the log has.', ref: 'g77' })])
    await pressed('A call no row of the log has.')
    const panel = await dialogNamed('A call no row of the log has.')
    await waitFor(() => expect(fieldsOf(panel)).toEqual({ When: '08:00:00', Who: 'Chief' }))
    expect(panel.getByText('The day\'s log holds no more of this line.')).toBeTruthy()
  })

  it('gives the keyboard back to the line when the panel is closed', async () => {
    serving([DESK])
    const line = await (await findLog()).findByRole('button', { name: APPROVED })
    line.focus()
    fireEvent.click(line)
    await dialogNamed(APPROVED)
    fireEvent(screen.getByRole('dialog', { name: APPROVED }), new Event('cancel', { cancelable: true }))
    await waitFor(() => expect(document.activeElement).toBe(line))
  })
})
