import { act, render } from '@testing-library/react'
import { RouterProvider } from 'react-router/dom'
import { onTestFinished } from 'vitest'
import { createAppRouter } from '../app/router'
import type { Screen } from '../app/screens'
import { aControls } from './controls'
import { aMeta } from './meta'
import { aMorning } from './morning'
import { pageOver } from './page'
import { aProcessList } from './processes'
import { aScheduler } from './scheduler'

interface Options {
  /** The screen, as it stands after the `#`: `/run`. Today when none is given, as the page opens. */
  hash?: string
  /** The page's address before the `#`: `?day=best_case`. */
  search?: string
  /** What the fake server answers besides the version and the four reads of the bar, which it always answers (the practice day, in sandbox mode). */
  answers?: Parameters<typeof pageOver>[0]
  /** The screens of the page, when a test needs one that fails or one that says what it was given. */
  screens?: readonly Screen[]
}

/** What the bar reads on every screen: the version, the desk, the morning (the run and the count of Approvals), the scheduler, the controls, the processes. */
const BAR = {
  'GET /api/version': { json: { version: 'v1' } },
  'GET /api/meta': { json: aMeta() },
  'GET /api/morning': { json: aMorning() },
  'GET /api/scheduler': { json: aScheduler() },
  'GET /api/controls': { json: aControls() },
  'GET /api/processes': { json: aProcessList() },
}

/** Draw the whole page as a browser at this address would, over a fake server. */
export function openApp({ hash = '/today', search = '', answers = {}, screens }: Options = {}) {
  window.history.replaceState(null, '', `/${search}#${hash}`)
  const page = pageOver({ ...BAR, ...answers })
  const router = screens === undefined ? createAppRouter() : createAppRouter(screens)
  onTestFinished(() => router.dispose())
  const { unmount } = render(<RouterProvider router={router} />, { wrapper: page.wrapper })
  return { ...page, router, unmount }
}

/** Go to another screen the way a person does: the address changes. */
export async function goTo(hash: string): Promise<void> {
  await act(async () => {
    window.location.hash = hash
    await Promise.resolve()
  })
}
