import { lazy, Suspense, useMemo } from 'react'
import type { Screen } from '../screens'
import { useScreen } from './useScreen'

/**
 * What the open screen has docked at the right edge of the window, if it has anything: its `dock`, fetched when the screen is open. It stands beside
 * the page's main, not in it, so that it reaches the edge of the window and the foot of it however wide the page is. Most screens have none.
 */
export function ScreenDock({ screens }: { screens: readonly Screen[] }) {
  const { id } = useScreen()
  const load = screens.find((screen) => screen.id === id)?.dock
  const Docked = useMemo(() => (load === undefined ? null : lazy(() => load().then(({ Component }) => ({ default: Component })))), [load])
  if (Docked === null) return null
  return <Suspense fallback={null}><Docked /></Suspense>
}
