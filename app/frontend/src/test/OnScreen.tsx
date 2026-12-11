import { useState, type ReactNode } from 'react'
import { createMemoryRouter } from 'react-router'
import { RouterProvider } from 'react-router/dom'
import { SCREENS } from '../app/screens'

/** What the page's routes carry of a screen, in `handle`: its id, its name and its row of tabs. A screen the route table does not list is an error. */
function handleOf(id: string) {
  const found = SCREENS.find((screen) => screen.id === id)
  if (found === undefined) throw new Error(`The route table has no screen called ${id}.`)
  return { id: found.id, label: found.label, room: found.room }
}

/**
 * Draws a part of a screen on the screen with this id (Today when none is said), in the page's kind of router, for a test of a part that asks which
 * screen is on view (`useScreen`): the part is the route's element, and the route carries the screen's own handle, as the page's routes do.
 */
export function OnScreen({ id = 'today', children }: { id?: string; children: ReactNode }) {
  const [router] = useState(() => createMemoryRouter([{ path: '*', element: children, handle: handleOf(id) }], { initialEntries: [`/${id}`] }))
  return <RouterProvider router={router} />
}
