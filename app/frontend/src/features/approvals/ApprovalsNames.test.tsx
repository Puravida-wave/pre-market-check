import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { Person } from '../../api/meta'
import { ANA, aMeta, BEN, TOM } from '../../test/meta'
import { dialogNamed } from '../../test/parts'
import { posted } from '../../test/sent'
import { nameBox, openDialogs, SAY_WHO } from '../who/test/askPage'
import { aDeskAnswer } from '../who/test/answers'
import { APPROVE_PLATFORM, approving, asAna, platformCard, POST } from './test/decidePage'

const DANA: Person = { name: 'Dana Fox', role: 'aomc_analyst', codes: false, set_at: '2026-12-01T21:36:52Z', story_at: '07:45' }
const NOT_SAVED = 'Dana Fox is not saved at the desk, so no role can go on the record.'
const REASON = 'The subject is not clear.'

/** Whether a change sent to the desk names Dana: the desk keeps her only when she is the one who said who she is. */
const namesDana = (body: unknown): boolean => typeof body === 'object' && body !== null && 'name' in body && body.name === DANA.name

describe('To decide: the dialog of a decision says whether the name is saved before the decision is sent', () => {
  it('says the saved person at the page and their role, and says a typed name the desk did not save is not saved', async () => {
    const { dialog } = await approving()
    expect(nameBox(dialog)).toHaveProperty('value', 'Ana Ruiz')
    expect(await dialog.findByText('Ana Ruiz is saved at the desk as AOMC analyst.')).toBeTruthy()
    fireEvent.change(nameBox(dialog), { target: { value: 'Dana Fox' } })
    expect(await dialog.findByText(NOT_SAVED)).toBeTruthy()
    expect(dialog.getByRole('button', { name: SAY_WHO })).toBeTruthy()
  })

  it('lets a person say who they are inside the dialog, keeps the reason that was typed, and decides under the name that was saved', async () => {
    let saved = false
    const people = () => [ANA, TOM, BEN, ...(saved ? [DANA] : [])]
    const page = await asAna({
      'GET /api/meta': () => ({ json: aMeta({ people: people() }) }),
      'PUT /api/desk': (seen) => {
        saved = saved || namesDana(seen.body)
        return { json: aDeskAnswer({ people: people() }) }
      },
    })
    fireEvent.click((await platformCard()).getByRole('button', { name: 'Reject with a reason' }))
    const dialog = await dialogNamed('Reject the draft to Platform Support')
    fireEvent.change(dialog.getByLabelText('Why are you rejecting it?'), { target: { value: REASON } })
    fireEvent.change(nameBox(dialog), { target: { value: 'Dana Fox' } })
    fireEvent.click(await dialog.findByRole('button', { name: SAY_WHO }))
    const who = within(await screen.findByRole('region', { name: SAY_WHO }))
    expect(openDialogs()).toHaveLength(1)
    fireEvent.click(who.getByRole('radio', { name: 'AOMC analyst' }))
    fireEvent.click(who.getByRole('button', { name: 'Save who I am' }))
    await waitFor(() => expect(screen.queryByRole('region', { name: SAY_WHO })).toBeNull())
    const back = within(screen.getByRole('dialog', { name: 'Reject the draft to Platform Support' }))
    expect(openDialogs()).toHaveLength(1)
    expect(back.getByLabelText('Why are you rejecting it?')).toHaveProperty('value', REASON)
    expect(nameBox(back)).toHaveProperty('value', 'Dana Fox')
    expect(await back.findByText('Dana Fox is saved at the desk as AOMC analyst.')).toBeTruthy()
    fireEvent.click(back.getByRole('button', { name: 'Reject this text' }))
    const sent = { ...APPROVE_PLATFORM, decision: 'rejected', by: 'Dana Fox', note: REASON }
    await waitFor(() => expect(posted(page).filter((one) => `${one.method} ${one.url}` === POST).map((one) => one.body)).toEqual([sent]))
  })
})
