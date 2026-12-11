import { fireEvent, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { aTerminal } from '../../features/terminal/test/answers'
import { openApp } from '../../test/open'
import { aRunPipeline } from '../../test/runSteps'
import { STUB_SCREENS } from '../../test/screens'

const strip = (name: string) => screen.getByRole('button', { name })
const answers = { 'GET /api/pipeline': { json: aRunPipeline() }, 'GET /api/terminal': { json: aTerminal() } }
const onScreen = async (hash: string, heading: string) => {
  const page = openApp({ hash, screens: STUB_SCREENS, answers })
  await screen.findByRole('heading', { level: 1, name: heading })
  return page
}

describe('the two panels the page opens over every screen of the Engine room', () => {
  it.each([['/run', 'Run'], ['/logs', 'Logs'], ['/evals', 'Evals']])('opens the steps of the run from the strip on %s', async (hash, heading) => {
    await onScreen(hash, heading)
    fireEvent.click(strip('Run steps'))
    const panel = within(await screen.findByRole('dialog', { name: 'Run steps' }))
    expect(await panel.findByText(`${aRunPipeline().where} ${aRunPipeline().one_line}`)).toBeTruthy()
  })

  it.each([['/run', 'Run'], ['/logs', 'Logs'], ['/evals', 'Evals']])(
    'opens the Terminal at the foot from the strip on %s, and hides it from its own button',
    async (hash, heading) => {
      await onScreen(hash, heading)
      fireEvent.click(strip('Terminal'))
      const terminal = within(await screen.findByRole('region', { name: 'Terminal' }))
      expect(await terminal.findByText(/A line may be one of these/)).toBeTruthy()
      fireEvent.click(terminal.getByRole('button', { name: 'Hide' }))
      expect(screen.queryByRole('region', { name: 'Terminal' })).toBeNull()
    },
  )

  it('reads nothing for either panel until a person opens it', async () => {
    const page = await onScreen('/run', 'Run')
    expect(page.server.asked().filter((one) => /\/api\/(pipeline|terminal)/.test(one))).toEqual([])
    fireEvent.click(strip('Terminal'))
    await screen.findByText(/A line may be one of these/)
    expect(page.server.asked().filter((one) => /\/api\/(pipeline|terminal)/.test(one))).toEqual(['GET /api/terminal'])
  })
})
