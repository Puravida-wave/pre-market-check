import { fireEvent, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { TOM } from '../../../test/meta'
import { held } from '../../../test/held'
import { aLive, aRunning } from '../../../test/live'
import { aMorning } from '../../../test/morning'
import { posted } from '../../../test/sent'
import type { Answers } from '../../../test/sent'
import { aBoard, london, xetra } from '../test/answers'
import { asPerson } from '../test/holdPage'
import { board, drawn, marketsDrawn } from '../test/boardPage'

const LIVE = 'GET /api/live'
const AGENT_ENDED = { state: 'ran', reason: 'The agent finished and wrote its findings.', at: '2026-12-01T21:50:00Z' }
const WORKING = aLive({
  running: [
    aRunning({ kind: 'agents', title: 'Run of the agents', seconds: 47, step: { number: 2, of: 5, name: 'Look into the flagged items' }, can_stop: true }),
  ],
})

/** Today over a fake server, with what a test changes laid over the practice morning; Your morning, once Today is drawn. */
async function yourMorning(answers: Answers = {}) {
  const page = board(undefined, { [LIVE]: { json: aLive() }, ...answers })
  await marketsDrawn()
  return { page, card: within(await screen.findByRole('region', { name: 'Your morning' })) }
}

describe('Today: Your morning, the four steps', () => {
  it('stands under the line of how fresh the data is and above the markets, with the four steps in order', async () => {
    const { card } = await yourMorning()
    const names = card.getAllByRole('listitem').map((step) => step.querySelector('.dx-step-name')?.textContent)
    expect(names).toEqual(['Checks', 'Agents', 'Decide', 'Hold or trade'])
    const main = screen.getByRole('main')
    const fresh = main.querySelector('.dx-freshness')
    const morning = main.querySelector('[aria-label="Your morning"], section:has(.dx-morning)')
    const markets = within(main).getByRole('region', { name: 'Markets' })
    expect(fresh?.compareDocumentPosition(morning ?? main)).toBe(Node.DOCUMENT_POSITION_FOLLOWING)
    expect(morning?.compareDocumentPosition(markets)).toBe(Node.DOCUMENT_POSITION_FOLLOWING)
  })

  it('says when the checks were done, and has no button of its own for them: Run the checks stands once, above', async () => {
    const { card } = await yourMorning()
    expect(card.getByText('Done at 21:36.')).toBeTruthy()
    expect(card.queryByRole('button', { name: 'Run the checks' })).toBeNull()
    expect(screen.getAllByRole('button', { name: 'Run the checks' })).toHaveLength(1)
  })

  it('has no Needs you card any more: the count and the link to To decide are a step of Your morning', async () => {
    const { card } = await yourMorning()
    expect(screen.queryByRole('region', { name: 'Needs you' })).toBeNull()
    expect(card.getByText('Waiting for you: 2 drafts to decide, 1 explanation to confirm.')).toBeTruthy()
    expect(card.getByRole('link', { name: 'Open To decide' }).getAttribute('href')).toBe('#/to-decide')
  })

  it('says, when nothing waits, the sentence and then the server\'s own reason, and has no link', async () => {
    const waiting = { drafts: [], explanations: [] }
    const { card } = await yourMorning({ 'GET /api/morning': { json: aMorning({ morning: { ...aMorning().morning, waiting } }) } })
    expect(card.getByText(/^Nothing waits for you\. The agent finished and wrote its findings\./)).toBeTruthy()
    expect(card.queryByRole('link', { name: 'Open To decide' })).toBeNull()
  })
})

describe('Today: Your morning, the agents', () => {
  it('says the agents have not started and offers Run the agents, which asks before it sends anything', async () => {
    const { page, card } = await yourMorning()
    expect(card.getByText('Not started.')).toBeTruthy()
    fireEvent.click(card.getByRole('button', { name: 'Run the agents' }))
    expect(await screen.findByRole('dialog', { name: 'Run the agents' })).toBeTruthy()
    expect(posted(page)).toEqual([])
  })

  it('marks the agents step as the one a person is at, once the checks are done', async () => {
    const { card } = await yourMorning()
    const now = card.getAllByRole('listitem').filter((step) => step.getAttribute('aria-current') === 'step')
    expect(now.map((step) => step.querySelector('.dx-step-name')?.textContent)).toEqual(['Agents'])
    expect(within(now[0] ?? screen.getByRole('main')).getByText('Now')).toBeTruthy()
  })

  it('shows the step they are at, the seconds the server counted and a bar of the step\'s number, with Stop, and no Run the agents', async () => {
    const { card } = await yourMorning({ [LIVE]: { json: WORKING } })
    expect(await card.findByText(/Step 2 of 5 · Look into the flagged items/)).toBeTruthy()
    expect(card.getByText('47 s')).toBeTruthy()
    const bar = card.getByRole('progressbar', { name: 'Step 2 of 5' })
    expect([bar.getAttribute('max'), bar.getAttribute('value')]).toEqual(['5', '2'])
    expect(card.getByRole('button', { name: 'Stop' })).toBeTruthy()
    expect(card.queryByRole('button', { name: 'Run the agents' })).toBeNull()
  })

  it('offers no Stop for a run the server says cannot be stopped', async () => {
    const live = aLive({ running: [aRunning({ kind: 'agents', can_stop: false })] })
    const { card } = await yourMorning({ [LIVE]: { json: live } })
    expect(await card.findByText(/Step 3 of 6/)).toBeTruthy()
    expect(card.queryByRole('button', { name: 'Stop' })).toBeNull()
  })

  it('says when the agents were done, and offers no second run', async () => {
    const { card } = await yourMorning({ 'GET /api/morning': { json: aMorning({ agent: AGENT_ENDED }) } })
    expect(card.getByText('Done at 21:50.')).toBeTruthy()
    expect(card.queryByRole('button', { name: 'Run the agents' })).toBeNull()
  })

  it('says the server\'s own words when the agents are off, whole, and offers no run', async () => {
    const reason = 'The agent stage is switched off in config/flags.json.'
    const { card } = await yourMorning({ 'GET /api/morning': { json: aMorning({ agent: { state: 'off', reason } }) } })
    expect(card.getByText(reason)).toBeTruthy()
    expect(card.queryByRole('button', { name: 'Run the agents' })).toBeNull()
  })

  it('says the server\'s refusal beside the button when Run the agents is refused', async () => {
    const refusal = { status: 403, json: { error: { code: 'role_not_allowed', message: 'Only a saved person may start the agents.' } } }
    const { card } = await yourMorning({ 'POST /api/agents': refusal })
    fireEvent.click(card.getByRole('button', { name: 'Run the agents' }))
    const dialog = within(await screen.findByRole('dialog', { name: 'Run the agents' }))
    fireEvent.change(dialog.getByLabelText('Your name'), { target: { value: 'Ana Ruiz' } })
    fireEvent.click(dialog.getByRole('button', { name: 'Start under your name' }))
    expect((await card.findByRole('alert')).textContent).toBe('Refused: Only a saved person may start the agents.')
  })
})

describe('Today: Your morning, hold or trade', () => {
  it('lists the markets that are due and not decided, and a press opens that market\'s panel', async () => {
    await asPerson(TOM, { [LIVE]: { json: aLive() } })
    const card = within(await screen.findByRole('region', { name: 'Your morning' }))
    const due = within(await card.findByRole('table', { name: 'Markets to hold or trade' }))
    expect(due.getAllByRole('rowheader').map((row) => row.textContent)).toEqual(['London', 'Xetra'])
    fireEvent.click(due.getByRole('button', { name: 'Open Xetra' }))
    expect(await screen.findByRole('dialog', { name: 'Xetra' })).toBeTruthy()
  })

  it('says every market that is due is decided when the server lists a hold or trade for each', async () => {
    const decided = ['XLON', 'XETR'].map((market) => ({ market, decision: 'hold', by: 'Tom Baker', at: '07:50', recorded_at: '2026-12-01T21:40:00Z' }))
    await asPerson(TOM, { [LIVE]: { json: aLive() } }, aBoard({ decisions: decided, markets: [london(), xetra()] }))
    const card = within(await screen.findByRole('region', { name: 'Your morning' }))
    expect(await card.findByText('Every market that is due is decided.')).toBeTruthy()
    expect(card.queryByRole('table', { name: 'Markets to hold or trade' })).toBeNull()
  })

  it('says who may, and who the person is saved as, with Change who you are, for a role that may not decide; the button sends nothing', async () => {
    const { page, card } = await yourMorning()
    expect(card.getByText('Only the Execution trader holds or trades. Say who you are first.')).toBeTruthy()
    fireEvent.click(card.getByRole('button', { name: 'Change who you are' }))
    expect(await screen.findByRole('dialog', { name: 'Say who you are' })).toBeTruthy()
    expect(page.server.seen.filter((one) => one.method !== 'GET')).toEqual([])
  })

  it('says the server could not read which markets are decided, and never that every market is', async () => {
    const problems = [{ part: 'decisions', sentence: 'decisions.json could not be read.' }]
    await asPerson(TOM, { [LIVE]: { json: aLive() } }, aBoard({ decisions: null, problems }))
    const card = within(await screen.findByRole('region', { name: 'Your morning' }))
    expect(await card.findByText(/decisions\.json could not be read\./)).toBeTruthy()
    expect(card.queryByText('Every market that is due is decided.')).toBeNull()
  })
})

describe('Today: Your morning while it is read', () => {
  it('says it is reading your morning while the morning is held, keeps the title of the screen, and draws the four steps when it comes', async () => {
    const gate = held()
    board(undefined, { [LIVE]: { json: aLive() }, 'GET /api/morning': { json: aMorning(), held: gate.until } })
    await drawn()
    expect(screen.getByRole('heading', { level: 1, name: 'Today' })).toBeTruthy()
    expect(await screen.findByText('Reading your morning.')).toBeTruthy()
    gate.release()
    const card = within(await screen.findByRole('region', { name: 'Your morning' }))
    expect(await card.findByText('Done at 21:36.')).toBeTruthy()
    expect(screen.queryByText('Reading your morning.')).toBeNull()
  })
})
