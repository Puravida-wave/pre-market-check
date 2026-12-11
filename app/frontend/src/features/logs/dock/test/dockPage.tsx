import { screen, within } from '@testing-library/react'
import { vi } from 'vitest'
import type { Live } from '../../../../api/live'
import type { Process } from '../../../../api/processes'
import { SCREENS, type Screen } from '../../../../app/screens'
import { aLive } from '../../../../test/live'
import { openApp } from '../../../../test/open'
import { aProcessList } from '../../../../test/processes'
import type { Answers } from '../../../../test/sent'

/** A window wide enough for the sidebar to start open (1280 and over), and one too narrow for it. */
export const WIDE = 1400
export const NARROW = 1100

/** The width of the window as it is when the page opens: the sidebar starts open or collapsed by it. Put back with `vi.unstubAllGlobals()`. */
export const atWidth = (pixels: number) => vi.stubGlobal('innerWidth', pixels)

export const DOCK = 'Logs of the day'

/** The reads of the live log the page has made, as they were asked. */
export const liveReads = (page: Pick<ReturnType<typeof openApp>, 'server'>) => page.server.asked().filter((asked) => asked.startsWith('GET /api/live'))

/** What a screen of the page says in these tests: its own title, and nothing that is read from the server. */
function ThePage() {
  return <h1>The page</h1>
}

const MAIN = SCREENS.find((screen) => screen.dock !== undefined)

/** Today, the one the page's list of screens gives a dock: a test that opens it opens the real sidebar, and nothing of the screen. */
const dockedScreen = (): Screen & { dock: NonNullable<Screen['dock']> } => {
  if (MAIN?.dock === undefined) throw new Error('No screen of the list of screens has a dock.')
  return { ...MAIN, load: async () => ({ Component: ThePage }), dock: MAIN.dock }
}

/** Two screens: the one that has the dock, with the dock the list of screens gives it, and another, with none. */
export const SCREENS_OF_THE_TEST: readonly Screen[] = [
  dockedScreen(),
  { id: 'to-decide', label: 'To decide', room: 'desk', load: async () => ({ Component: ThePage }) },
]

/** The sidebar, once it has been fetched and drawn: it is a chunk of its own. */
export const waitForDock = () => screen.findByRole('complementary', { name: DOCK })

/** The sidebar as it stands now. */
export const dock = () => within(screen.getByRole('complementary', { name: DOCK }))

/** The live log of the sidebar, once the sidebar has read it. */
export const findLines = async () => within(await dock().findByRole('log', { name: 'Live log' }))

export interface Options {
  /** The processes of the page, as GET /processes lists them: none run unless a test says so. */
  processes?: Process[]
  answers?: Answers
  /** The width of the window when the page opens. */
  width?: number
}

/** The page on Today, with its sidebar beside it, over a server whose live log is this answer, in a window of this width. */
export function beside(live: Live | (() => Live) = aLive(), { processes = [], answers, width = WIDE }: Options = {}) {
  atWidth(width)
  return openApp({
    hash: `/${SCREENS_OF_THE_TEST[0]?.id}`,
    screens: SCREENS_OF_THE_TEST,
    answers: {
      'GET /api/live': () => ({ json: typeof live === 'function' ? live() : live }),
      'GET /api/processes': { json: aProcessList(processes) },
      ...answers,
    },
  })
}

/** The page of the test is drawn: the sidebar is not waited for by this. */
export const pageDrawn = () => screen.findByRole('heading', { level: 1, name: 'The page' })
