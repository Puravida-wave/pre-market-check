import { act, render, screen, within } from '@testing-library/react'
import { vi } from 'vitest'
import type { Live } from '../../../../api/live'
import type { Process } from '../../../../api/processes'
import type { Seen } from '../../../../test/fakeServer'
import { aLive } from '../../../../test/live'
import { aMeta } from '../../../../test/meta'
import { pageOver } from '../../../../test/page'
import { aProcessList } from '../../../../test/processes'
import { Standing } from './Standing'

const LOG = 'Live log'
export const RUNNING = 'Running now'

/** What the server answers for the live log: one answer, or a function of the request that gives the answer of the moment. */
type Serving = Live | ((seen: Seen) => Live)

export interface Options {
  live?: Serving
  /** The processes of the page, as GET /processes lists them: the titles of the lines come from them when the process no longer runs. */
  processes?: Process[]
  answers?: Parameters<typeof pageOver>[0]
}

/** The live log, over a server that answers as `options` say, in the page's own providers. */
export function openLive({ live = aLive(), processes = [], answers }: Options = {}) {
  const asLive = (seen: Seen) => ({ json: typeof live === 'function' ? live(seen) : live })
  const page = pageOver({
    'GET /api/live': asLive,
    'GET /api/processes': { json: aProcessList(processes) },
    'GET /api/meta': { json: aMeta() },
    ...answers,
  })
  render(<Standing />, { wrapper: page.wrapper })
  return page
}

/** The live log, once it has been drawn with what the server said. */
export const waitForLog = () => screen.findByRole('log', { name: LOG })

/** The lines of the log as they stand now. */
export const log = () => within(screen.getByRole('log', { name: LOG }))

/** The lines of the log, once it has been drawn. */
export const findLog = async () => within(await screen.findByRole('log', { name: LOG }))

/** The strip of what runs now, as it stands. */
export const strip = () => within(screen.getByRole('region', { name: RUNNING }))

/** The strip of what runs now, once it has been drawn. */
export const findStrip = async () => within(await screen.findByRole('region', { name: RUNNING }))

/** The words of what the page's panels say is open: `closed`, `the list`, or the id of the process. */
export const panelSays = () => screen.getByRole('status', { name: 'The Processes panel' }).textContent

/**
 * Stands in for the browser's observer of the foot of the lines: it says, when told, whether the foot is in view. The page asks the browser whether
 * the person has scrolled up, and works out no position of its own. Put back with `vi.unstubAllGlobals()`.
 */
export function watchTheFoot(): (inView: boolean) => void {
  let said: (inView: boolean) => void = () => undefined
  vi.stubGlobal('IntersectionObserver', class {
    constructor(callback: (entries: { isIntersecting: boolean }[]) => void) {
      said = (inView) => callback([{ isIntersecting: inView }])
    }

    observe = () => undefined
    disconnect = () => undefined
  })
  return (inView) => act(() => said(inView))
}
