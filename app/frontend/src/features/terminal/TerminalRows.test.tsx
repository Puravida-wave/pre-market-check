import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { Reply } from '../../test/fakeServer'
import { dialogNamed, fieldsOf } from '../../test/parts'
import { refusal } from '../../test/refusal'
import { aTerminal, printed } from './test/answers'
import { dock, opened, typeLine } from './test/terminalPage'

const STATUS = 'python3 -m premarket status practice'
const APPROVE = 'python3 -m premarket approve practice'
const earlier = async () => within(await dock().findByRole('list', { name: 'Lines typed earlier' }))

describe('a line typed before opens what the desk log says of it, in the panel on the right', () => {
  it('opens a line that ran: who typed it, when, what the guard did and how it ended', async () => {
    await opened()
    fireEvent.click((await earlier()).getByRole('button', { name: STATUS }))
    const panel = await dialogNamed(STATUS)
    expect(fieldsOf(panel)).toEqual({
      Line: STATUS,
      'Typed by': 'Ana Ruiz',
      When: '2026-11-04 07:50:00Z',
      'What the guard did': 'Let it through',
      'How it ended': 'exit 0 · 1 s',
    })
  })

  it('opens a line the guard refused with the guard\'s sentence, and no ending, as it did not run', async () => {
    await opened()
    fireEvent.click((await earlier()).getByRole('button', { name: APPROVE }))
    const panel = await dialogNamed(APPROVE)
    expect(fieldsOf(panel)).toEqual({
      Line: APPROVE,
      'Typed by': 'Tom Baker',
      When: '2026-11-04 07:51:00Z',
      'What the guard did': 'Refused it',
      "The guard's sentence": 'Approving is for a named person in the app.',
    })
  })

  it('says not recorded for what the log did not record, and never leaves a blank', async () => {
    const [ran] = aTerminal().history ?? []
    if (ran === undefined) throw new Error('The sample terminal has no history.')
    const gaps = { ...ran, by: null, at: null, exit: null, seconds: null }
    await opened({ answers: { 'GET /api/terminal': { json: aTerminal({ history: [gaps] }) } } })
    fireEvent.click((await earlier()).getByRole('button', { name: STATUS }))
    const panel = await dialogNamed(STATUS)
    expect(fieldsOf(panel)).toMatchObject({ 'Typed by': 'not recorded', When: 'not recorded', 'How it ended': 'exit not recorded · how long not recorded' })
  })

  it('names a line whose text the log did not record as that, and opens it too', async () => {
    const [ran] = aTerminal().history ?? []
    if (ran === undefined) throw new Error('The sample terminal has no history.')
    await opened({ answers: { 'GET /api/terminal': { json: aTerminal({ history: [{ ...ran, line: null }] }) } } })
    fireEvent.click((await earlier()).getByRole('button', { name: 'line not recorded' }))
    expect(fieldsOf(await dialogNamed('line not recorded'))).toMatchObject({ Line: 'line not recorded' })
  })

  it('gives the keyboard back to the line when the panel is closed', async () => {
    await opened()
    const opener = (await earlier()).getByRole('button', { name: STATUS })
    opener.focus()
    fireEvent.click(opener)
    await dialogNamed(STATUS)
    fireEvent(screen.getByRole('dialog', { name: STATUS }), new Event('cancel', { cancelable: true }))
    await waitFor(() => expect(document.activeElement).toBe(opener))
  })
})

describe('a line run in this panel opens how it came out, in the panel on the right', () => {
  const ranOnce = async (answer: Reply) => {
    await opened({ name: 'Ana Ruiz', answers: { 'POST /api/terminal': answer } })
    await dock().findByText(/A line may be one of these/)
    typeLine(STATUS)
    return within(await dock().findByRole('list', { name: 'Lines run in this panel' }))
  }

  it('opens a line that ran: what happened, how it ended, that it was not cut, its cost and its process', async () => {
    const lines = await ranOnce({ json: printed({ cost_usd: '$0.04' }) })
    fireEvent.click(lines.getByRole('button', { name: STATUS }))
    expect(fieldsOf(await dialogNamed(STATUS))).toEqual({
      Line: STATUS,
      'What happened': 'It ran',
      'How it ended': 'exit 0 · 2 s',
      'What it printed': 'All of it',
      Cost: '$0.04, as Claude Code estimates it',
      Process: 'p1, in the Processes panel',
    })
  })

  it('says that what it printed was cut, and gives no cost when the server gave none', async () => {
    const lines = await ranOnce({ json: printed({ truncated: true }) })
    fireEvent.click(lines.getByRole('button', { name: STATUS }))
    const fields = fieldsOf(await dialogNamed(STATUS))
    expect(fields['What it printed']).toBe('Only its end: the command printed more than this')
    expect(fields).not.toHaveProperty('Cost')
  })

  it('opens a refused line with the server\'s sentence word for word', async () => {
    const lines = await ranOnce(refusal(403, 'Approving is for a named person in the app. Logged.'))
    fireEvent.click(lines.getByRole('button', { name: STATUS }))
    expect(fieldsOf(await dialogNamed(STATUS))).toEqual({
      Line: STATUS,
      'What happened': 'The guard refused it',
      "The guard's sentence": 'Approving is for a named person in the app. Logged.',
    })
  })

  it('opens a line the server could not be reached for, and says it is not known whether it ran', async () => {
    const lines = await ranOnce('unreachable')
    fireEvent.click(lines.getByRole('button', { name: STATUS }))
    expect(fieldsOf(await dialogNamed(STATUS))).toEqual({
      Line: STATUS,
      'What happened': 'Not known whether it ran',
      'What the page was told': 'The app could not reach the server. Check that it is still running.',
    })
  })
})
