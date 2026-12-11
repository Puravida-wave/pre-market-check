import { Button } from '@shared/ui/ui'
import type { Held } from '../../../api/live'
import { LiveRows } from './LiveRows'
import { jumpWords } from './liveWords'
import { newSince } from './newSince'
import { useAnnouncement } from './useAnnouncement'
import { useFollowing } from './useFollowing'
import { useOpening } from './useOpening'
import { useTitleOf } from './useTitleOf'

const WAITING = 'Waiting for the first line…'
const NOTHING_YET = 'The day has no line in its log yet.'

/**
 * The lines, oldest at the top and the newest at the foot, as a terminal draws them. The box is a log: a person who has not scrolled up sees each new
 * line as it comes; one who has is left where they are, and a button says how many lines came and goes back to the newest. The box is a polite live
 * region, but the lines in it are not read out one by one: a screen reader is told at most every 5 seconds what is new.
 */
export function LiveLines({ held }: { held: Held }) {
  const { entries, running } = held
  const newest = entries.at(-1)?.id ?? null
  const follow = useFollowing(newest)
  const said = useAnnouncement(entries)
  const titleOf = useTitleOf(running)
  const opening = useOpening()
  return (
    <>
      <div ref={follow.box} className="dx-live-log" role="log" aria-label="Live log" aria-live="polite" aria-relevant="additions" tabIndex={0}>
        <p className="sr-only">{said}</p>
        {entries.length === 0 && <p className="dx-none">{running.length > 0 ? WAITING : NOTHING_YET}</p>}
        <div className="dx-live-lines" aria-live="off">
          <LiveRows entries={entries} titleOf={titleOf} canOpen={opening.canOpen} onOpen={opening.open} />
        </div>
        <span ref={follow.foot} />
      </div>
      {follow.heldAt !== null && <Button small onClick={follow.jump}>{jumpWords(newSince(entries, follow.heldAt).length)}</Button>}
      {opening.panel}
    </>
  )
}
