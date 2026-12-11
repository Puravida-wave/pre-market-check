import { useNavigate } from 'react-router'
import type { Room, Screen } from '../screens'

/** What the button to a row of tabs says: the row it leads to. */
const WORDS: Record<Room, string> = { desk: 'Desk', engine: 'Engine room' }

/**
 * The one plain button that switches the row of tabs: from the desk's tabs to the Engine room's, and back. It goes to the first screen of the other row
 * and the address says so. It opens no menu: the row it leads to is the one that takes its place.
 */
export function RoomButton({ screens, room }: { screens: readonly Screen[]; room: Room }) {
  const navigate = useNavigate()
  const other: Room = room === 'desk' ? 'engine' : 'desk'
  const first = screens.find((screen) => screen.room === other)
  if (first === undefined) return null
  return <button type="button" className="dx-bar-btn" data-room={other} onClick={() => void navigate(`/${first.id}`)}>{WORDS[other]}</button>
}
