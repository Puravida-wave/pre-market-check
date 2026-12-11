import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { PROCESS_FOLLOW_MS } from '../../api/polling'
import { PanelsProvider } from '../../app/layout/panels'
import { OnScreen } from '../../test/OnScreen'
import { aMeta } from '../../test/meta'
import { aProcess, aProcessDetail, aProcessList, aRunningProcess } from '../../test/processes'
import { pageOver } from '../../test/page'
import { tick } from '../../test/time'
import { RunAgents } from './RunAgents'
import { ToolProgress } from './ToolProgress'
import { anAgentsStarted } from './test/answers'

const serving = { list: aProcessList(), detail: aProcessDetail() }
const agents = (patch: Parameters<typeof aRunningProcess>[0] = {}) => aRunningProcess({ id: 'p9', kind: 'agents', title: 'Run of the agents', ...patch })

/** A card that holds the button that starts the agents, which says Run while they do not work, and the block that follows what it starts. */
function Card() {
  return (
    <section aria-label="The agents' card">
      <RunAgents working={false} />
      <ToolProgress tools={['agents', 'stop']} />
    </section>
  )
}

async function agentsAtWork() {
  const page = pageOver({
    'GET /api/meta': { json: aMeta() },
    'GET /api/processes': () => ({ json: serving.list }),
    'GET /api/processes/p9': () => ({ json: serving.detail }),
    'POST /api/agents': { json: { ...anAgentsStarted(), process: 'p9' } },
    'POST /api/agents/stop': { json: { ok: true } },
  })
  render(<OnScreen><PanelsProvider><Card /></PanelsProvider></OnScreen>, { wrapper: page.wrapper })
  fireEvent.click(await screen.findByRole('button', { name: 'Run the agents' }))
  const dialog = within(await screen.findByRole('dialog', { name: 'Run the agents' }))
  fireEvent.change(dialog.getByLabelText('Your name'), { target: { value: 'Ana Ruiz' } })
  fireEvent.click(dialog.getByRole('button', { name: 'Start under your name' }))
  const block = within(await screen.findByRole('status', { name: 'What the last tool said' }))
  return { page, block }
}

describe('Stop, in the block of a card that follows the agents', () => {
  beforeEach(() => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    serving.list = aProcessList([agents()])
    serving.detail = aProcessDetail(agents())
  })
  afterEach(() => vi.useRealTimers())

  it('stands in the block while the process of the agents runs: the one Stop of the agents, which asks the name it stops under', async () => {
    const { page, block } = await agentsAtWork()
    fireEvent.click(await block.findByRole('button', { name: 'Stop' }))
    const dialog = within(await screen.findByRole('dialog', { name: 'Stop the agents' }))
    fireEvent.change(dialog.getByLabelText('Your name'), { target: { value: 'Ana Ruiz' } })
    fireEvent.click(dialog.getByRole('button', { name: 'Stop the agents' }))
    await waitFor(() => expect(page.server.sent('POST /api/agents/stop')).toEqual([{ by: 'Ana Ruiz' }]))
  })

  it('is gone when the process has ended: there is nothing left to stop', async () => {
    const { block } = await agentsAtWork()
    await block.findByRole('button', { name: 'Stop' })
    const ended = aProcess({ id: 'p9', kind: 'agents', title: 'Run of the agents', state: 'done', sentence: 'It ended with exit code 0.' })
    serving.list = aProcessList([ended])
    serving.detail = aProcessDetail(ended)
    await tick(PROCESS_FOLLOW_MS * 2)
    await waitFor(() => expect(block.queryByRole('button', { name: 'Stop' })).toBeNull())
  })

  it('is not in the block of the checks: the checks run to their end and are not stopped from the page', async () => {
    serving.list = aProcessList([agents({ kind: 'checks', title: 'Run the checks' })])
    serving.detail = aProcessDetail(agents({ kind: 'checks', title: 'Run the checks' }))
    const { block } = await agentsAtWork()
    expect(await block.findByText('Run the checks')).toBeTruthy()
    expect(block.queryByRole('button', { name: 'Stop' })).toBeNull()
  })
})

const NOTHING = 'No run of the agents that this App started works on practice, so there is nothing to stop here. Nothing was changed.'

describe('a Stop that finds nothing to stop', () => {
  /** Stop pressed on a card that still says the agents work, when the server finds no run of theirs: it says so, and the person did nothing wrong. */
  async function stopped() {
    const page = pageOver({
      'GET /api/meta': { json: aMeta() },
      'GET /api/processes': { json: aProcessList() },
      'POST /api/agents/stop': { status: 409, json: { error: { code: 'nothing_running', message: NOTHING } } },
    })
    render(
      <OnScreen>
        <PanelsProvider><section aria-label="The agents' card"><RunAgents working /><ToolProgress tools={['stop']} /></section></PanelsProvider>
      </OnScreen>,
      { wrapper: page.wrapper },
    )
    fireEvent.click(await screen.findByRole('button', { name: 'Stop' }))
    const dialog = within(await screen.findByRole('dialog', { name: 'Stop the agents' }))
    fireEvent.change(dialog.getByLabelText('Your name'), { target: { value: 'Ana Ruiz' } })
    fireEvent.click(dialog.getByRole('button', { name: 'Stop the agents' }))
    return screen.findByRole('status', { name: 'What the last tool said' })
  }

  it('is said as a plain notice in the server\'s sentence, not as a refusal of the person: no "Refused", no red, no Failed', async () => {
    const block = await stopped()
    expect(within(block).getByText(NOTHING)).toBeTruthy()
    expect(block.textContent).not.toMatch(/Refused|Failed/)
    expect(block.getAttribute('data-tone')).toBe('notice')
  })

  it('says no Done and offers no way to what it made, since it made nothing, and can be dismissed', async () => {
    const block = await stopped()
    expect(within(block).queryByText('Done')).toBeNull()
    expect(within(block).queryByRole('link')).toBeNull()
    fireEvent.click(within(block).getByRole('button', { name: 'Dismiss' }))
    await waitFor(() => expect(screen.queryByRole('status', { name: 'What the last tool said' })).toBeNull())
  })
})
