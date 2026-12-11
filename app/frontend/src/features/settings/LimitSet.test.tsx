import { fireEvent, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { aSetLimit } from '../../test/controls'
import { part } from '../../test/parts'
import { main } from '../../test/screen'
import { LATE_MS, tick } from '../../test/time'
import { change, fill, form, KEY, LABEL, REFUSAL, refusing, saidSet, SET, setIt } from './test/limitPage'
import { ANA_SAID, openSettings } from './test/settingsPage'

describe('Settings: a limit is sent as typed, and the server has the last word', () => {
  it('sets the limit under the saved name with the key, the value as typed and the reason, and says what the server answered, not what was typed', async () => {
    const page = await openSettings({}, { name: ANA_SAID, answers: { [SET]: { json: aSetLimit({ value: 0.9 }) } } })
    await change()
    fill(' 90% ', 'The room agreed')
    setIt()
    await waitFor(() => expect(page.server.sent(SET)).toEqual([{ key: KEY, value: '90%', by: 'Ana Ruiz', why: 'The room agreed' }]))
    await waitFor(() => expect(screen.queryByRole('form', { name: `Change: ${LABEL}` })).toBeNull())
    expect(saidSet()).toBe(`Set: ${LABEL} is now 0.9, under Ana Ruiz.`)
    expect(document.activeElement).toBe(main().getByRole('button', { name: `Set ${LABEL}` }))
  })

  it('sends no reason when none was given, and reads the controls again so that the table shows what was set', async () => {
    let set = false
    const page = await openSettings({}, { name: ANA_SAID, answers: { [SET]: () => { set = true; return { json: aSetLimit() } } } })
    const reads = () => page.server.asked().filter((asked) => asked.startsWith('GET /api/controls')).length
    const before = reads()
    await change()
    fill('0.9')
    setIt()
    await waitFor(() => expect(set).toBe(true))
    expect(page.server.sent(SET)).toEqual([{ key: KEY, value: '0.9', by: 'Ana Ruiz' }])
    await waitFor(() => expect(reads()).toBeGreaterThan(before))
  })

  it('keeps the status line in the page before it has anything to say, so that what it says is announced', async () => {
    await openSettings()
    await main().findByRole('button', { name: `Set ${LABEL}` })
    expect(saidSet()).toBe('')
  })

  it('goes back to the value with the server\'s sentence beside it when the server refuses, and sends once', async () => {
    const page = await openSettings({}, { name: ANA_SAID, answers: { [SET]: refusing(403, 'role_not_allowed', REFUSAL) } })
    await change()
    fill('0.9')
    setIt()
    expect((await form().findByRole('alert')).textContent).toBe(REFUSAL)
    expect(document.activeElement).toBe(form().getByLabelText('New value'))
    expect(page.server.sent(SET)).toHaveLength(1)
    expect(saidSet()).toBe('')
  })

  it('shows the server\'s sentence for a number it cannot read, beside the value, and lets the person type again and check again', async () => {
    const bad = refusing(400, 'bad_setting', 'The limit must be a number above 0 and at most 1.')
    const page = await openSettings({}, { name: ANA_SAID, answers: { [SET]: bad } })
    await change()
    fill(' about a half ')
    expect(form().getByRole('group', { name: 'Check before it is set' }).textContent).toContain('New: about a half')
    expect(page.server.sent(SET)).toEqual([])
    setIt()
    expect((await form().findByRole('alert')).textContent).toBe('The limit must be a number above 0 and at most 1.')
    fill('0.5')
    expect((await form().findByRole('group', { name: 'Check before it is set' })).textContent).toContain('New: 0.5')
    expect(form().queryByRole('alert')).toBeNull()
  })

  it('does not say a refusal the person already saw on the page again after the form is closed', async () => {
    await openSettings({}, { name: ANA_SAID, answers: { [SET]: refusing(403, 'role_not_allowed', REFUSAL) } })
    await change()
    fill('0.9')
    setIt()
    await form().findByRole('alert')
    fireEvent.click(form().getByRole('button', { name: 'Cancel' }))
    await waitFor(() => expect(screen.queryByRole('form', { name: `Change: ${LABEL}` })).toBeNull())
    expect(part('The limits').queryByRole('alert')).toBeNull()
  })
})

describe('Settings: a limit whose answer comes late', () => {
  beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
  afterEach(() => vi.useRealTimers())

  it('does not set a second time while the first is being sent, by the button or by Enter', async () => {
    const page = await openSettings({}, { name: ANA_SAID, answers: { [SET]: { json: aSetLimit(), delayMs: LATE_MS } } })
    await change()
    fill('0.9')
    setIt()
    await waitFor(() => expect(form().getByRole('button', { name: 'Set it under my name' }).getAttribute('aria-disabled')).toBe('true'))
    setIt()
    fireEvent.submit(screen.getByRole('form', { name: `Change: ${LABEL}` }))
    expect(screen.getByRole('form', { name: `Change: ${LABEL}` })).toBeTruthy()
    await tick(LATE_MS)
    await waitFor(() => expect(screen.queryByRole('form', { name: `Change: ${LABEL}` })).toBeNull())
    expect(page.server.sent(SET)).toHaveLength(1)
  })

  it('says on the page what the server refused when the person closed the form before it answered', async () => {
    const page = await openSettings({}, { name: ANA_SAID, answers: { [SET]: { ...refusing(403, 'role_not_allowed', REFUSAL), delayMs: LATE_MS } } })
    await change()
    fill('0.9')
    setIt()
    await waitFor(() => expect(page.server.sent(SET)).toHaveLength(1))
    fireEvent.click(form().getByRole('button', { name: 'Cancel' }))
    await waitFor(() => expect(screen.queryByRole('form', { name: `Change: ${LABEL}` })).toBeNull())
    expect(part('The limits').queryByRole('alert')).toBeNull()
    await tick(LATE_MS)
    const late = await part('The limits').findByRole('alert')
    expect(late.textContent).toBe(`${LABEL} was not set. Refused: ${REFUSAL}`)
  })
})
