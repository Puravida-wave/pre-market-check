import { useEffect, useState } from 'react'
import { Icon } from '../../../shared/ui/Icon'

type Side = 'rail' | 'info'
const KEY: Record<Side, string> = { rail: 'pm-side-rail', info: 'pm-side-info' }

function stored(side: Side): boolean {
  try {
    return window.localStorage.getItem(KEY[side]) === 'hidden'
  } catch {
    return false
  }
}

/** One side of the page, shown or hidden. The choice is kept in this browser. */
function useSide(side: Side): [boolean, () => void] {
  const [hidden, setHidden] = useState(() => stored(side))
  useEffect(() => {
    if (hidden) document.documentElement.dataset[side] = 'hidden'
    else delete document.documentElement.dataset[side]
    try {
      window.localStorage.setItem(KEY[side], hidden ? 'hidden' : 'shown')
    } catch {
      // The choice lasts for this visit only.
    }
  }, [side, hidden])
  return [hidden, () => setHidden(!hidden)]
}

/**
 * Two quiet switches: the chapters on the left, and the info on the right. Each is named for its side and is pressed while the side shows, so its
 * state is said once. On a window too narrow for the words only the pictures show. `info` is whether this page has an info column: without one,
 * its switch is left out, and the choice made for it is kept.
 */
export function SideToggles({ info }: { info: boolean }) {
  const [rail, toggleRail] = useSide('rail')
  const [infoHidden, toggleInfo] = useSide('info')
  return (
    <>
      <button type="button" className="btn btn-ghost btn-sm side-toggle" aria-pressed={!rail} title={rail ? 'Show chapters' : 'Hide chapters'} onClick={toggleRail}><Icon name="panel-left" /><span className="side-word">Chapters</span></button>
      {info && <button type="button" className="btn btn-ghost btn-sm side-toggle" aria-pressed={!infoHidden} title={infoHidden ? 'Show info' : 'Hide info'} onClick={toggleInfo}><Icon name="panel-right" /><span className="side-word">Info</span></button>}
    </>
  )
}
