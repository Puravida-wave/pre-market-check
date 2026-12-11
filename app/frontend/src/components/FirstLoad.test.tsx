import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { aBoard, anOverview } from '../features/board/test/answers'
import { held } from '../test/held'
import { aMorning } from '../test/morning'
import { openApp } from '../test/open'
import { aFeedback } from '../features/decisions/test/answers'

/** What a desk screen says while the server has not answered the read it is made of: its title, and in words what it is reading. */
async function reading(hash: string, title: string, held_: Parameters<typeof openApp>[0]) {
  const page = openApp({ hash, ...held_ })
  expect(await screen.findByRole('heading', { level: 1, name: title })).toBeTruthy()
  return page
}

describe('the desk screens on their first read', () => {
  it('Today says it is reading the board while the board is held, and draws the answer when it comes', async () => {
    const gate = held()
    await reading('/today', 'Today', { answers: { 'GET /api/board': { json: aBoard(), held: gate.until }, 'GET /api/overview': { json: anOverview() } } })
    expect(await screen.findByText('Reading The board.')).toBeTruthy()
    gate.release()
    expect(await screen.findByText(aBoard().answer)).toBeTruthy()
    expect(screen.queryByText('Reading The board.')).toBeNull()
  })

  it('To decide says it is reading what waits for you while the morning is held, and draws it when it comes', async () => {
    const gate = held()
    await reading('/to-decide', 'To decide', { answers: { 'GET /api/morning': { json: aMorning(), held: gate.until } } })
    expect(await screen.findByText('Reading What waits for you.')).toBeTruthy()
    gate.release()
    expect(await screen.findByText(/^Waiting for you: 2 drafts to decide/)).toBeTruthy()
    expect(screen.queryByText('Reading What waits for you.')).toBeNull()
  })

  it('Record says it is reading the desk\'s feedback while the feedback is held, and draws it when it comes', async () => {
    const gate = held()
    await reading('/record', 'Record', { answers: { 'GET /api/feedback': { json: aFeedback(), held: gate.until } } })
    expect(await screen.findByText("Reading The desk's feedback.")).toBeTruthy()
    gate.release()
    expect(await screen.findByText(/^On file for this day:/)).toBeTruthy()
    expect(screen.queryByText("Reading The desk's feedback.")).toBeNull()
  })
})

/** The screens of the Engine room, the read each is made of, and what each says while that read is held. */
const ENGINE_ROOM = [
  { hash: '/run', title: 'Run', read: 'GET /api/pipeline', says: 'Reading The run.' },
  { hash: '/logs', title: 'Logs', read: 'GET /api/logs', says: 'Reading The logs.' },
  { hash: '/sources', title: 'Sources', read: 'GET /api/pipeline', says: 'Reading The sources.' },
  { hash: '/evals', title: 'Evals', read: 'GET /api/evals', says: 'Reading The evals.' },
  { hash: '/settings', title: 'Settings', read: 'GET /api/controls', says: 'Reading The settings.' },
] as const

describe('the Engine room screens on their first read', () => {
  for (const { hash, title, read, says } of ENGINE_ROOM) {
    it(`${title} keeps its title and says "${says}" while its read is held`, async () => {
      await reading(hash, title, { answers: { [read]: { json: {}, held: held().until } } })
      expect(await screen.findByText(says)).toBeTruthy()
    })
  }
})

