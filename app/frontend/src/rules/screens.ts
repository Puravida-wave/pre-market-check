import { SCREENS, type Room } from '../app/screens'

/** The ids of the screens, as the route table lists them. The page, its tests and these rules are built from that one list: the harness keeps none. */
export const SCREEN_IDS: readonly string[] = SCREENS.map((screen) => screen.id)

/** The row of tabs a screen is in, by its id. A screen the route table does not list is an error, never a guess. */
export function roomOf(id: string): Room {
  const found = SCREENS.find((screen) => screen.id === id)
  if (found === undefined) throw new Error(`The route table has no screen called ${id}.`)
  return found.room
}
