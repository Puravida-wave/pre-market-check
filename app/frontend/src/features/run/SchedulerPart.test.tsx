import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { aScheduler } from '../../test/scheduler'
import { refusal } from '../../test/refusal'
import { part } from '../../test/screen'
import { showing } from './test/runPage'
import { button, pressThrough, sentTo, TOOLS } from './test/toolsPage'

const STARTED = '2026-11-04T07:00:00Z'

describe('Run: the scheduler', () => {
  it('says it is off with its next job, and lists its jobs with the cost of the one that starts the agents', async () => {
    await showing({ answers: TOOLS })
    expect(part('Scheduler').getByText('Off. Next: pre-open, Thu 5 Nov 07:00 UTC.')).toBeTruthy()
    expect(part('Scheduler').getByRole('cell', { name: 'Starts them, up to $5.00' })).toBeTruthy()
    expect(part('Scheduler').getByRole('cell', { name: 'Not started' })).toBeTruthy()
    expect(part('Scheduler').getByRole('columnheader', { name: 'At (UTC)' })).toBeTruthy()
  })

  it('lists the jobs in the dialog of Start, with the time of each and whether it starts the agents, and sends nothing before its button', async () => {
    const page = await showing({ answers: TOOLS })
    fireEvent.click(button('Scheduler', 'Start'))
    const dialog = within(await screen.findByRole('dialog', { name: 'Start the scheduler' }))
    expect(dialog.getByText(/A job that starts the agents uses Claude/)).toBeTruthy()
    expect(dialog.getAllByRole('listitem').map((one) => one.textContent)).toEqual([
      'pre-open at 07:00 UTC: does not start the agents.',
      'agents at 07:20 UTC: starts the agents, up to $5.00.',
    ])
    expect(sentTo(page, '/api/scheduler/start')).toEqual([])
  })

  it('starts it under the name given', async () => {
    const page = await showing({ answers: TOOLS })
    await pressThrough('Scheduler', 'Start', 'Start the scheduler', 'Start the scheduler')
    await waitFor(() => expect(sentTo(page, '/api/scheduler/start')).toEqual([{ by: 'Ana Ruiz' }]))
  })

  it('stops a scheduler that this App started, under the name given', async () => {
    const page = await showing({
      answers: { ...TOOLS, 'GET /api/scheduler': { json: aScheduler({ running: true, ours: true, started_by: 'Ana Ruiz', started_at: STARTED }) } },
    })
    expect(await part('Scheduler').findByText(/^On: started by Ana Ruiz at 07:00 from this App\./)).toBeTruthy()
    await pressThrough('Scheduler', 'Stop', 'Stop the scheduler', 'Stop the scheduler')
    await waitFor(() => expect(sentTo(page, '/api/scheduler/stop')).toEqual([{ by: 'Ana Ruiz' }]))
  })

  it('cannot stop a scheduler that was started outside this App, and says where to stop it', async () => {
    await showing({ answers: { ...TOOLS, 'GET /api/scheduler': { json: aScheduler({ running: true, ours: false }) } } })
    const stop = await part('Scheduler').findByRole('button', { name: 'Stop' })
    expect(stop.getAttribute('aria-disabled')).toBe('true')
    expect(stop.getAttribute('title')).toBe('It was not started from this App: stop it where it runs.')
  })

  it('says the server\'s sentence and that the next job is not recorded when the schedule could not be read, and draws no table of jobs', async () => {
    const unread = aScheduler({ jobs: null, next: null, last: null, is_example: null, timezone: null, problem: 'config/schedule.json cannot be read.' })
    await showing({ answers: { ...TOOLS, 'GET /api/scheduler': { json: unread } } })
    expect(await part('Scheduler').findByText('config/schedule.json cannot be read.')).toBeTruthy()
    expect(part('Scheduler').getByText('Off. Next job: not recorded.')).toBeTruthy()
    expect(part('Scheduler').queryByRole('table')).toBeNull()
    expect(part('Scheduler').getByRole('button', { name: 'Start' })).toBeTruthy()
  })

  it('says the server\'s sentence when the schedule has a problem, and that no job is written when the list is empty', async () => {
    await showing({ answers: { ...TOOLS, 'GET /api/scheduler': { json: aScheduler({ problem: 'config/schedule.json is not valid JSON.', jobs: [] }) } } })
    expect(await part('Scheduler').findByText('config/schedule.json is not valid JSON.')).toBeTruthy()
    expect(part('Scheduler').getByText('No job is written in config/schedule.json.')).toBeTruthy()
  })

  it('says that the scheduler is being read, and that it could not be, in the server\'s words, with the rest of the screen standing', async () => {
    await showing({ answers: { ...TOOLS, 'GET /api/scheduler': refusal(409, 'The scheduler file is locked.') } })
    expect(await part('Scheduler').findByText(/^The scheduler could not be read: The scheduler file is locked\./)).toBeTruthy()
    expect(part('The steps')).toBeTruthy()
  })
})
