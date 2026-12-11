import { hrefOf } from '../../lib/hash'
import type { ToolName } from './toolWords'

/** A way to something a tool made or changed, as a link. */
export interface MadeLink {
  words: string
  href: string
}

const TODAY: MadeLink = { words: 'Open Today', href: hrefOf('today') }
const TO_DECIDE: MadeLink = { words: 'Open To decide', href: hrefOf('to-decide') }
const LOGS: MadeLink = { words: 'Open the Logs', href: hrefOf('logs') }

/** Where to look at what each tool made: the screens that show it. Stopping the agents made nothing but a record in the logs. */
export const MADE: Record<ToolName, readonly MadeLink[]> = {
  checks: [TODAY, { words: 'Open Sources', href: hrefOf('sources') }, LOGS],
  agents: [TO_DECIDE, TODAY, LOGS],
  stop: [{ words: 'Open Run', href: hrefOf('run') }, LOGS],
  recheck: [TODAY, TO_DECIDE, LOGS],
  scheduler: [{ words: 'Open Run', href: hrefOf('run') }, LOGS],
  score: [{ words: 'Open Evals', href: hrefOf('evals') }, LOGS],
  path: [{ words: 'Open Evals', href: hrefOf('evals') }, LOGS],
  saved: [TODAY, LOGS],
  reset: [TODAY, { words: 'Open Settings', href: hrefOf('settings') }],
}

/** The links of a tool's result, left out the one to the screen the person is on: a link to where they are leads nowhere, so none is drawn. */
export const awayFrom = (links: readonly MadeLink[], here: string): readonly MadeLink[] => links.filter((link) => link.href !== hrefOf(here))
