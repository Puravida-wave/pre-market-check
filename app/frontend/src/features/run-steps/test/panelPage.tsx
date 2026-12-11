import { render, screen, within } from '@testing-library/react'
import { RunStrip } from '../../../app/layout/RunStrip'
import { PanelsProvider } from '../../../app/layout/panels'
import { anAgents } from '../../../test/agents'
import { aProcessList } from '../../../test/processes'
import { aRunPipeline } from '../../../test/runSteps'
import { aControls } from '../../../test/controls'
import { aMorning } from '../../../test/morning'
import { pageOver } from '../../../test/page'
import { aScheduler } from '../../../test/scheduler'
import { RunStepsPanel } from '../RunStepsPanel'

type Answers = Parameters<typeof pageOver>[0]

/**
 * The page's frame as far as the panel needs it: the run strip of the Engine room, with its buttons, and the panel, over a server that answers the
 * steps and what the strip reads. The panel is drawn by the frame once, whatever the screen.
 */
export function framed(answers: Answers = {}) {
  const page = pageOver({
    'GET /api/pipeline': { json: aRunPipeline() },
    'GET /api/morning': { json: aMorning() },
    'GET /api/scheduler': { json: aScheduler() },
    'GET /api/controls': { json: aControls() },
    'GET /api/processes': { json: aProcessList() },
    'GET /api/agents': { json: anAgents() },
    ...answers,
  })
  render(
    <PanelsProvider>
      <RunStrip />
      <RunStepsPanel />
    </PanelsProvider>,
    { wrapper: page.wrapper },
  )
  return page
}

/** The panel, as a dialog named Run steps, or null while it is closed. */
export const gone = () => screen.queryByRole('dialog', { name: 'Run steps' })

/** The open panel's content. */
export const drawer = () => within(screen.getByRole('dialog', { name: 'Run steps' }))

/** The line of a step in the open panel, found by its name. */
export const stepLine = (name: string): HTMLElement => {
  const found = drawer().getByRole('button', { name }).closest('li')
  if (found === null) throw new Error(`The panel has no line for ${name}.`)
  return found
}
