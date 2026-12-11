import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { dialogNamed } from '../../test/parts'
import { posted } from '../../test/sent'
import { LATE_MS, tick } from '../../test/time'
import { approving, NOT_ALLOWED, platformCard, POST } from './test/decidePage'

const REASON = 'Only the AOMC analyst may approve or reject a draft.'

describe('To decide: the server refuses a decision on a draft', () => {
  it('shows the server\'s own sentence, keeps the dialog open and what was typed, and records nothing on the page', async () => {
    const { dialog } = await approving({ [POST]: NOT_ALLOWED })
    fireEvent.change(dialog.getByLabelText('Note (optional)'), { target: { value: 'Checked.' } })
    fireEvent.click(dialog.getByRole('button', { name: 'Approve this text' }))
    expect(await dialog.findByText(REASON)).toBeTruthy()
    expect(screen.getByRole('dialog')).toBeTruthy()
    expect(dialog.getByLabelText('Note (optional)')).toHaveProperty('value', 'Checked.')
  })

  it('says nothing of an earlier refusal when the dialog is opened again', async () => {
    const { dialog } = await approving({ [POST]: NOT_ALLOWED })
    fireEvent.click(dialog.getByRole('button', { name: 'Approve this text' }))
    await dialog.findByText(REASON)
    fireEvent.click(dialog.getByRole('button', { name: 'Cancel' }))
    expect(screen.queryByRole('alert')).toBeNull()
    fireEvent.click((await platformCard()).getByRole('button', { name: 'Approve' }))
    const again = await dialogNamed('Approve the draft to Platform Support')
    expect(again.queryByText(REASON)).toBeNull()
  })
})

describe('To decide: a refusal that comes after the person closed the dialog', () => {
  beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
  afterEach(() => vi.useRealTimers())

  it('says on the page what the server refused, until they dismiss it', async () => {
    const { page, dialog } = await approving({ [POST]: { ...NOT_ALLOWED, delayMs: LATE_MS } })
    fireEvent.click(dialog.getByRole('button', { name: 'Approve this text' }))
    await waitFor(() => expect(posted(page)).toHaveLength(1))
    fireEvent.click(dialog.getByRole('button', { name: 'Cancel' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(screen.queryByRole('alert')).toBeNull()
    await tick(LATE_MS)
    const alert = await screen.findByRole('alert')
    expect(alert.textContent).toContain(REASON)
    expect(alert.textContent).toContain('refused')
    fireEvent.click(within(alert).getByRole('button', { name: 'Dismiss' }))
    await waitFor(() => expect(screen.queryByRole('alert')).toBeNull())
  })
})
