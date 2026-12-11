import { screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { aLive, aLiveLine } from '../../../test/live'
import { goTo } from '../../../test/open'
import { beside, dock, DOCK, findLines, liveReads, pageDrawn, waitForDock } from './test/dockPage'

afterEach(() => vi.unstubAllGlobals())

const LINES = aLive({ lines: [aLiveLine({ id: 'a', text: 'Read the data.' }), aLiveLine({ id: 'b', text: 'Checked the clocks.' })] })

describe('the Logs sidebar of Today: the live log of the day', () => {
  it('stands beside the page, outside its main, as the logs of the day: Today\'s own dock of the list of screens', async () => {
    beside()
    const side = await waitForDock()
    expect(screen.getByRole('main').contains(side)).toBe(false)
    expect(within(side).getByRole('heading', { level: 2, name: 'Logs' })).toBeTruthy()
    expect(within(screen.getByRole('main')).getByRole('heading', { level: 1, name: 'The page' })).toBeTruthy()
  })

  it('holds the live log: the lines the server gives, in a log of their own', async () => {
    beside(LINES)
    await waitForDock()
    const lines = await findLines()
    expect(lines.getByText('Read the data.')).toBeTruthy()
    expect(lines.getByText('Checked the clocks.')).toBeTruthy()
  })

  it('reads the live log of the day and no table of rows of the log: the log of the day is read only when a line is pressed', async () => {
    const page = beside(LINES)
    await waitForDock()
    await findLines()
    expect(liveReads(page)).toHaveLength(1)
    expect(page.server.asked().filter((asked) => asked.startsWith('GET /api/logs'))).toEqual([])
    expect(dock().queryByRole('table')).toBeNull()
  })

  it('goes to the Logs screen from the foot of the sidebar', async () => {
    beside(LINES)
    await waitForDock()
    const link = await dock().findByRole('link', { name: 'Open the logs →' })
    expect(link.getAttribute('href')).toBe('#/logs')
  })

  it('is on Today only: the other screens have no sidebar', async () => {
    beside(LINES)
    await waitForDock()
    await pageDrawn()
    await goTo('/to-decide')
    await waitFor(() => expect(screen.queryByRole('complementary', { name: DOCK })).toBeNull())
  })
})
