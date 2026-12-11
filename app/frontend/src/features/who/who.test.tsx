import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { aPipeline } from '../../test/answers'
import { aMeta, ROLES } from '../../test/meta'
import { openApp } from '../../test/open'
import { deskBar, findDeskBar } from '../../test/bar'
import { openWhoForm } from '../../test/who'
import { aDeskAnswer } from './test/answers'

const PUT = 'PUT /api/desk'
const bar = () => within(deskBar())
const sent = (page: Awaited<ReturnType<typeof open>>) => page.server.seen.filter((one) => one.method === 'PUT').map((one) => one.body)

/** The page, on a screen that needs no answer of its own, over a desk that saves whoever is said, once its bar is drawn. */
async function open(answers: NonNullable<Parameters<typeof openApp>[0]>['answers'] = {}) {
  const page = openApp({ hash: '/sources', answers: { 'GET /api/pipeline': { json: aPipeline() }, [PUT]: { json: aDeskAnswer() }, ...answers } })
  await findDeskBar()
  return page
}

describe('who is at the page: a person says who they are on the name form, and the desk saves it under that name', () => {
  it('knows nobody until a person says who they are', async () => {
    await open()
    expect(await bar().findByRole('button', { name: 'Say who you are' })).toBeTruthy()
  })

  it('saves the name and the role the desk lists for it with PUT /desk, and then says them in the bar as initials, name and role', async () => {
    const page = await open()
    const form = await openWhoForm('Ana Ruiz')
    fireEvent.click(form.getByRole('button', { name: 'Save who I am' }))
    const button = await bar().findByRole('button', { name: 'Ana Ruiz, AOMC analyst. Change who you are' })
    expect(button.textContent).toBe('ARAna Ruiz · AOMC analyst')
    expect(sent(page)).toEqual([{ name: 'Ana Ruiz', role: 'aomc_analyst', by: 'Ana Ruiz', codes: true }])
    expect(screen.queryByRole('dialog', { name: 'Say who you are' })).toBeNull()
  })

  it('asks for a role when the name is new, and saves nothing until there is one', async () => {
    // The desk keeps what it was told: the next reading of it lists the person just saved.
    const mira = { name: 'Mira Chen', role: 'engineer', codes: false, set_at: '2026-12-01T21:36:52Z' }
    let saved = false
    const page = await open({
      'GET /api/meta': () => ({ json: aMeta({ people: saved ? [...(aMeta().people ?? []), mira] : aMeta().people }) }),
      [PUT]: () => {
        saved = true
        return { json: aDeskAnswer({ people: [...(aMeta().people ?? []), mira] }) }
      },
    })
    const form = await openWhoForm('Mira Chen')
    fireEvent.click(form.getByRole('button', { name: 'Save who I am' }))
    expect((await form.findByRole('alert')).textContent).toBe('Choose your role.')
    expect(sent(page)).toEqual([])
    fireEvent.click(form.getByRole('radio', { name: 'Engineer' }))
    fireEvent.click(form.getByRole('button', { name: 'Save who I am' }))
    expect(await bar().findByRole('button', { name: 'Mira Chen, Engineer. Change who you are' })).toBeTruthy()
    expect(sent(page)).toEqual([{ name: 'Mira Chen', role: 'engineer', by: 'Mira Chen' }])
  })

  it('starts the form from the name said last, and the role the desk saved for it', async () => {
    await open()
    const first = await openWhoForm('Tom Baker')
    fireEvent.click(first.getByRole('button', { name: 'Save who I am' }))
    await bar().findByRole('button', { name: 'Tom Baker, Execution trader. Change who you are' })
    fireEvent.click(bar().getByRole('button', { name: 'Tom Baker, Execution trader. Change who you are' }))
    const again = within(await screen.findByRole('dialog', { name: 'Say who you are' }))
    expect(again.getByLabelText('Your name')).toHaveProperty('value', 'Tom Baker')
    expect(again.getByRole('radio', { name: 'Execution trader' })).toHaveProperty('checked', true)
  })

  it('refuses a name that is not a name before it asks the server, in words', async () => {
    const page = await open()
    const form = await openWhoForm('x')
    fireEvent.click(form.getByRole('button', { name: 'Save who I am' }))
    expect((await form.findByRole('alert')).textContent).toBe('Type your full name.')
    expect(sent(page)).toEqual([])
  })

  it('offers the roles as a row of choices that the desk lists, never a list that drops down', async () => {
    await open()
    const form = await openWhoForm()
    expect(form.getAllByRole('radio').map((one) => one.closest('label')?.textContent)).toEqual(Object.values(ROLES).map((role) => role.label))
    expect(form.queryByRole('combobox')).toBeNull()
  })

  it('says why there is no role to choose when the desk could not read its roles, and why none is suggested when it could not read its people', async () => {
    const problems = [{ part: 'roles', sentence: 'The roles file is missing.' }]
    const page = await open({ 'GET /api/meta': { json: aMeta({ roles: null, people: null, problems }) } })
    const form = await openWhoForm('Mira Chen')
    expect((await form.findAllByText('The desk could not read its roles, so no role can be chosen.')).length).toBeGreaterThan(0)
    expect(form.getByText('The desk could not read its list of people, so no name is suggested.')).toBeTruthy()
    fireEvent.click(form.getByRole('button', { name: 'Save who I am' }))
    expect((await form.findByRole('alert')).textContent).toBe('The desk could not read its roles, so no role can be chosen.')
    expect(sent(page)).toEqual([])
  })

  it('keeps the name when another day is opened: who you are does not belong to a day', async () => {
    await open()
    const form = await openWhoForm('Tom Baker')
    fireEvent.click(form.getByRole('button', { name: 'Save who I am' }))
    await bar().findByRole('button', { name: 'Tom Baker, Execution trader. Change who you are' })
    window.history.replaceState(null, '', '/?day=best_case#/sources')
    window.dispatchEvent(new PopStateEvent('popstate'))
    await waitFor(() => expect(bar().getByRole('button', { name: 'Tom Baker, Execution trader. Change who you are' })).toBeTruthy())
  })

  it('shows the server\'s own sentence when the desk refuses to save, and the form stays open', async () => {
    await open({ [PUT]: { status: 400, json: { error: { code: 'bad_desk', message: 'A name needs a first and a last name.' } } } })
    const form = await openWhoForm('Ana Ruiz')
    fireEvent.click(form.getByRole('button', { name: 'Save who I am' }))
    expect(await form.findByText('A name needs a first and a last name.')).toBeTruthy()
    expect(screen.getByRole('dialog', { name: 'Say who you are' })).toBeTruthy()
    expect(bar().queryByRole('button', { name: /Change who you are/ })).toBeNull()
  })

  it('closes with Cancel, and sends nothing', async () => {
    const page = await open()
    const form = await openWhoForm('Ana Ruiz')
    fireEvent.click(form.getByRole('button', { name: 'Cancel' }))
    await waitFor(() => expect(screen.queryByRole('dialog', { name: 'Say who you are' })).toBeNull())
    expect(sent(page)).toEqual([])
  })

  it('gives the keyboard back to the button that opened the form', async () => {
    await open()
    const opener = await bar().findByRole('button', { name: 'Say who you are' })
    opener.focus()
    fireEvent.click(opener)
    const form = within(await screen.findByRole('dialog', { name: 'Say who you are' }))
    fireEvent.click(form.getByRole('button', { name: 'Cancel' }))
    await waitFor(() => expect(document.activeElement).toBe(opener))
  })
})
