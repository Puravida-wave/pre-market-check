import { createHashRouter, replace, type RouteObject } from 'react-router'
import { DeskLayout } from './layout/DeskLayout'
import { Failed } from './Failed'
import { SCREENS, type Screen } from './screens'
import { StartingUp } from './StartingUp'

/**
 * An address that names no screen of the desk (`#/markets`, `#/`, nothing) is replaced, in place, by Today's. What stands before the `#` is left as
 * it is.
 */
const toToday = () => replace('/today')

/**
 * The addresses the desk had before it had a Today, a To decide and a Record, and the screens they lead to now. A link or a bookmark of the old
 * address, with whatever follows it, is replaced in place by the new one, so every one of them still lands.
 */
const RENAMED: Readonly<Record<string, string>> = { board: 'today', approvals: 'to-decide', decisions: 'record' }

const renamedRoutes: RouteObject[] = Object.entries(RENAMED).map(([was, now]) => ({ path: `${was}/*`, loader: () => replace(`/${now}`) }))

function routeOf({ id, label, room, load }: Screen): RouteObject {
  // `:sub?` is the second part of an address: `#/run/trigger` is the Run screen and its part `trigger`. `:part?` is a third, when the second names a kind of
  // thing and not one: `#/run/agents/premarket-run` is the Run screen, with the agent `premarket-run` of its part `agents`.
  return { path: `${id}/:sub?/:part?`, handle: { id, label, room }, lazy: load }
}

/**
 * The page's router, on the hash of its address, as the desk's addresses have always been: `#/today`, `#/run`. It is made once, outside the React tree.
 * A screen that breaks, or whose code cannot be fetched, leaves the bar standing; one that breaks the bar itself leaves the page.
 */
export function createAppRouter(screens: readonly Screen[] = SCREENS) {
  return createHashRouter([
    {
      path: '/',
      element: <DeskLayout screens={screens} />,
      errorElement: <Failed frame="page" />,
      hydrateFallbackElement: <StartingUp />,
      children: [
        {
          errorElement: <Failed frame="screen" />,
          children: [{ index: true, loader: toToday }, ...screens.map(routeOf), ...renamedRoutes, { path: '*', loader: toToday }],
        },
      ],
    },
  ])
}
