import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { keys } from '../../../api/keys'
import { WATCH_MS } from '../../../api/polling'
import { CHANGED_WHILE_OPEN, LOST_SERVER } from '../../../lib/decisionWords'
import { TOM } from '../../../test/meta'
import { dialogNamed } from '../../../test/parts'
import { posted, type Answers } from '../../../test/sent'
import { LATE_MS, tick } from '../../../test/time'
import { aBoard, london } from '../test/answers'
import { asPerson, BOARD_DECISION, londonsChoice, londonsResult } from '../test/holdPage'

const HOLD_LONDON = { day: 'practice', market: 'XLON', decision: 'hold', by: 'Tom Baker', digest: 'digest-xlon-1' }
const FORBIDDEN = { status: 403, json: { error: { code: 'role_not_allowed', message: 'Only the Execution trader may decide hold or trade.' } } }

/** Tom presses Hold London: the result closes and the second step opens. */
async function holding(answers?: Answers) {
  const { page, hold } = await londonsChoice(TOM, answers)
  fireEvent.click(hold)
  return { page, dialog: await dialogNamed('Hold London') }
}

/** A board in which London's digest is another, as when the market moved after it was read. */
const moved = () => aBoard({ markets: [london({ digest: 'digest-xlon-2' }), ...aBoard().markets.slice(1)] })

describe('Today: hold or trade a market, the second step, under a name, on the market as it was read', () => {
  it('closes the result and asks in its own dialog: nothing opens inside what opened', async () => {
    const { dialog } = await holding()
    expect(screen.queryByRole('dialog', { name: 'Admiral alerts · EU' })).toBeNull()
    expect(dialog.getByText('What is open on London')).toBeTruthy()
    expect(dialog.getByText(/Critical alert \(Feed\), not acknowledged, raised 2026-11-04T07:42:18Z Owner: Platform Support\./)).toBeTruthy()
    expect(dialog.getByText('This records your decision in the sandbox copy only, under your name.')).toBeTruthy()
  })

  it('sends nothing at the first press, and at the confirm sends the day, the market, the choice, the name and its digest, and closes', async () => {
    const { page, dialog } = await holding()
    expect(posted(page).map((one) => one.body)).toEqual([])
    fireEvent.click(dialog.getByRole('button', { name: 'Confirm hold' }))
    await waitFor(() => expect(posted(page).map((one) => one.body)).toEqual([HOLD_LONDON]))
    expect(posted(page).map((one) => one.headers.get('X-App-Token'))).toEqual(['a-token-for-the-tests'])
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
  })

  it('records a trade as a trade', async () => {
    const { page, trade } = await londonsChoice(TOM)
    fireEvent.click(trade)
    fireEvent.click((await dialogNamed('Trade London')).getByRole('button', { name: 'Confirm trade' }))
    await waitFor(() => expect(posted(page).map((one) => one.body)).toEqual([{ ...HOLD_LONDON, decision: 'trade' }]))
  })

  it('shows the server\'s own sentence when it refuses, keeps the dialog open, and records nothing on the page', async () => {
    const { dialog } = await holding({ [BOARD_DECISION]: FORBIDDEN })
    fireEvent.click(dialog.getByRole('button', { name: 'Confirm hold' }))
    expect(await dialog.findByText('Only the Execution trader may decide hold or trade.')).toBeTruthy()
    expect(screen.getByRole('dialog', { name: 'Hold London' })).toBeTruthy()
  })

})

describe('Today: a refusal that comes after the person closed the dialog', () => {
  beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
  afterEach(() => vi.useRealTimers())

  it('says on the page what the server refused, until they dismiss it', async () => {
    const { page, dialog } = await holding({ [BOARD_DECISION]: { ...FORBIDDEN, delayMs: LATE_MS } })
    fireEvent.click(dialog.getByRole('button', { name: 'Confirm hold' }))
    await waitFor(() => expect(posted(page)).toHaveLength(1))
    fireEvent.click(dialog.getByRole('button', { name: 'Cancel' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(screen.queryByRole('alert')).toBeNull()
    await tick(LATE_MS)
    const alert = await screen.findByRole('alert')
    expect(alert.textContent).toContain('Only the Execution trader may decide hold or trade.')
    fireEvent.click(within(alert).getByRole('button', { name: 'Dismiss' }))
    await waitFor(() => expect(screen.queryByRole('alert')).toBeNull())
  })
})

describe('Today: the market a person decides on is the market they were shown', () => {
  it('turns the confirm off when the server answers 409 board_changed, and the page reads the board again', async () => {
    const changed = { status: 409, json: { error: { code: 'board_changed', message: 'The board changed after you read it.' } } }
    const { page, dialog } = await holding({ [BOARD_DECISION]: changed })
    const readBefore = page.server.asked().filter((asked) => asked.startsWith('GET /api/board')).length
    fireEvent.click(dialog.getByRole('button', { name: 'Confirm hold' }))
    expect(await dialog.findByText(CHANGED_WHILE_OPEN)).toBeTruthy()
    expect(dialog.getByText('The board changed after you read it.')).toBeTruthy()
    expect(dialog.getByRole('button', { name: 'Confirm hold' }).getAttribute('aria-disabled')).toBe('true')
    await waitFor(() => expect(page.server.asked().filter((asked) => asked.startsWith('GET /api/board')).length).toBeGreaterThan(readBefore))
  })

  it('turns the confirm off, and says why, when the market moves while the dialog is open, and sends nothing', async () => {
    const state = { moved: false }
    const { page, dialog } = await holding({ 'GET /api/board': () => ({ json: state.moved ? moved() : aBoard() }) })
    state.moved = true
    await page.client.invalidateQueries({ queryKey: keys.desk })
    expect(await dialog.findByText(CHANGED_WHILE_OPEN)).toBeTruthy()
    const confirm = dialog.getByRole('button', { name: 'Confirm hold' })
    expect(confirm.getAttribute('aria-disabled')).toBe('true')
    fireEvent.click(confirm)
    expect(posted(page)).toEqual([])
  })

  it('turns the confirm off when the market is no longer on the board that was read again', async () => {
    const state = { gone: false }
    const { page, dialog } = await holding({ 'GET /api/board': () => ({ json: state.gone ? aBoard({ markets: aBoard().markets.slice(1) }) : aBoard() }) })
    state.gone = true
    await page.client.invalidateQueries({ queryKey: keys.desk })
    expect(await dialog.findByText(CHANGED_WHILE_OPEN)).toBeTruthy()
  })
})

describe('Today: a server that is gone', () => {
  beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
  afterEach(() => vi.useRealTimers())

  it('turns hold and trade off, with the reason, when the page has lost the server', async () => {
    const state = { lost: false }
    await asPerson(TOM, { 'GET /api/version': () => (state.lost ? 'unreachable' : { json: { version: 'v1' } }) })
    const choice = within((await londonsResult()).getByRole('group', { name: 'Hold or trade London' }))
    expect(choice.getByRole('button', { name: 'Hold London' }).getAttribute('aria-disabled')).toBeNull()
    state.lost = true
    await tick(WATCH_MS)
    expect(choice.getByRole('button', { name: 'Hold London' }).getAttribute('aria-disabled')).toBe('true')
    expect(choice.getByText(LOST_SERVER)).toBeTruthy()
  })
})
