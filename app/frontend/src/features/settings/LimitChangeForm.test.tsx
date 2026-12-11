import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { main } from '../../test/screen'
import { aResetAnswer } from '../tools/test/answers'
import { change, fill, form, LABEL, saidSet, SET } from './test/limitPage'
import { ANA_SAID, openSettings } from './test/settingsPage'

describe('Settings: a limit is set in two steps, in a dialog, under a name the desk has saved', () => {
  it('says there is no name to set it under, and puts the name form in the dialog\'s place, when nobody said who they are', async () => {
    const page = await openSettings()
    await change()
    const dialog = within(await screen.findByRole('dialog', { name: `Set: ${LABEL}` }))
    expect(dialog.getByText('Nobody has said who they are, so a limit cannot be set under a name yet.')).toBeTruthy()
    fireEvent.click(dialog.getByRole('button', { name: 'Say who you are' }))
    expect(await screen.findByRole('dialog', { name: 'Say who you are' })).toBeTruthy()
    expect(screen.getAllByRole('dialog')).toHaveLength(1)
    expect(page.server.sent(SET)).toEqual([])
  })

  it('says a name nobody saved is not on the desk\'s list, and sets nothing under it', async () => {
    const page = await openSettings({}, { answers: { 'POST /api/sandbox/reset': { json: aResetAnswer() } } })
    fireEvent.click(await main().findByRole('button', { name: 'Make the copy again' }))
    const asking = within(await screen.findByRole('dialog', { name: 'Make the copy again' }))
    fireEvent.change(asking.getByLabelText('Your name'), { target: { value: 'Dana Fox' } })
    fireEvent.click(asking.getByRole('button', { name: 'Make the copy again' }))
    await waitFor(() => expect(screen.queryByRole('dialog', { name: 'Make the copy again' })).toBeNull())
    await change()
    const dialog = within(await screen.findByRole('dialog', { name: `Set: ${LABEL}` }))
    expect(dialog.getByText('Dana Fox is not on the desk\'s list yet, so a limit cannot be set under that name.')).toBeTruthy()
    expect(page.server.sent(SET)).toEqual([])
  })

  it('puts the keyboard in the new value when the form opens, and asks for something to be typed before it goes on', async () => {
    await openSettings({}, { name: ANA_SAID })
    await change()
    expect(document.activeElement).toBe(form().getByLabelText('New value'))
    fill('   ')
    expect((await form().findByRole('alert')).textContent).toBe('Type a number, such as 0.85.')
    expect(form().queryByText('Check before it is set')).toBeNull()
  })

  it('names the file that holds the limit and the unit its value is in', async () => {
    await openSettings({}, { name: ANA_SAID })
    fireEvent.click(await main().findByRole('button', { name: 'Set Check a broker again after' }))
    const broker = within(screen.getByRole('form', { name: 'Change: Check a broker again after' }))
    expect(broker.getByText('Kept in config/routing.json.')).toBeTruthy()
    expect(broker.getByText('minutes')).toBeTruthy()
  })

  it('shows the old and the new value and the name, sends nothing yet, and puts the keyboard on the check', async () => {
    const page = await openSettings({}, { name: ANA_SAID })
    await change()
    fill('0.9', 'The room agreed')
    const check = form().getByRole('group', { name: 'Check before it is set' })
    expect(check.textContent).toContain('Now: 0.85')
    expect(check.textContent).toContain('New: 0.9')
    expect(check.textContent).toContain('Why: The room agreed')
    expect(check.textContent).toContain('It will be recorded under Ana Ruiz.')
    expect(document.activeElement).toBe(check)
    expect(page.server.sent(SET)).toEqual([])
  })

  it('says "not set yet" for the old value of a limit nobody set', async () => {
    await openSettings({}, { name: ANA_SAID })
    fireEvent.click(await main().findByRole('button', { name: 'Set Check a broker again after' }))
    const broker = within(screen.getByRole('form', { name: 'Change: Check a broker again after' }))
    fireEvent.change(broker.getByLabelText('New value'), { target: { value: '15' } })
    fireEvent.click(broker.getByRole('button', { name: 'Review the change' }))
    expect(broker.getByRole('group', { name: 'Check before it is set' }).textContent).toContain('Now: not set yet')
    expect(broker.getByRole('group', { name: 'Check before it is set' }).textContent).toContain('New: 15 minutes')
  })

  it('goes back to the value with what was typed, and the keyboard in it', async () => {
    await openSettings({}, { name: ANA_SAID })
    await change()
    fill('0.9')
    fireEvent.click(form().getByRole('button', { name: 'Back' }))
    const value = form().getByLabelText('New value')
    expect(value).toHaveProperty('value', '0.9')
    expect(document.activeElement).toBe(value)
  })

  it('sets nothing when the form is cancelled', async () => {
    const page = await openSettings({}, { name: ANA_SAID })
    await change()
    fill('0.9')
    fireEvent.click(form().getByRole('button', { name: 'Cancel' }))
    await waitFor(() => expect(screen.queryByRole('form', { name: `Change: ${LABEL}` })).toBeNull())
    expect(page.server.sent(SET)).toEqual([])
    expect(saidSet()).toBe('')
  })
})
