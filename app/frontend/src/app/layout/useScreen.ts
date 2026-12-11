import { useMatches } from 'react-router'
import { SCREENS, type Room, type Screen } from '../screens'

/** What a route says about its screen, in `handle`: enough to name it. */
export type ScreenHandle = Pick<Screen, 'id' | 'label' | 'room'>

const isRoom = (room: unknown): room is Room => room === 'desk' || room === 'engine'

function isScreenHandle(handle: unknown): handle is ScreenHandle {
  if (typeof handle !== 'object' || handle === null) return false
  const named = 'id' in handle && typeof handle.id === 'string' && 'label' in handle && typeof handle.label === 'string'
  return named && 'room' in handle && isRoom(handle.room)
}

const FIRST = SCREENS[0]

/**
 * The screen the address names now. While no screen is matched (the address is being corrected) it is the first, Today, as the old addresses lead
 * there.
 */
export function useScreen(): ScreenHandle {
  const matches = useMatches()
  const named = matches.map((match) => match.handle).filter(isScreenHandle)
  const found = named.at(-1) ?? FIRST
  if (found === undefined) throw new Error('The route table has no screen.')
  return found
}
