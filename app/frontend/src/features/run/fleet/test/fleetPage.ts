import { screen, within } from '@testing-library/react'
import type { Agents } from '../../../../api/agents'
import { anAgents } from '../../../../test/agents'
import { aWholePipeline } from '../../../../test/runSteps'
import { main } from '../../../../test/screen'
import { showing as showingRun } from '../../test/runPage'

export { answer, main, part, rowsOf, timesAsked } from '../../../../test/screen'
export { atWork } from '../../../../test/runSteps'

/** The cells of a row of a table, as the person reads them. */
export const cellsOf = (row: HTMLElement): string[] => [...row.querySelectorAll('td')].map((cell) => cell.textContent ?? '')

/** The diagram's list of stages, found by its name. */
export const fleet = () => main().getByRole('list', { name: 'The fleet, in the order a run goes' })

/** One stage of the diagram, by the name it carries (`code`, `lead`, `helpers`, `findings`, `number`, `judge`, `person`, `recheck`). */
export function stage(name: string): HTMLElement {
  const found = [...fleet().children].find((one) => one.getAttribute('data-stage') === name)
  if (!(found instanceof HTMLElement)) throw new Error(`The diagram has no stage ${name}.`)
  return found
}

/** The diagram, for a query inside it. */
export const diagram = () => within(fleet())

type RunOptions = NonNullable<Parameters<typeof showingRun>[0]>
type Options = Omit<RunOptions, 'agents'> & { agents?: Agents }

/**
 * The Run screen, where the fleet stands, over a server that answers the team, the whole pipeline (every step of workflow.json, a run that waits for a
 * person), the log, and what the bar reads, as the fixtures have them, unless a test changes one. It waits for the screen's first sentence and for the
 * server's sentence of the agents.
 */
export async function showing({ agents = anAgents(), pipeline = aWholePipeline(), wait = true, ...options }: Options = {}) {
  const page = await showingRun({ ...options, agents, pipeline, wait })
  if (wait) await screen.findByText(agents.sentence)
  return page
}
