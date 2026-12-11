import { useState } from 'react'
import { useActivity } from '../../state/live'
import { isBlocked, isHeld } from '../../../shared/lib/format'
import { ActivityFeed } from './feed/ActivityFeed'

/** Closed until it is wanted. Blocked calls, and the times the stop check held a run, are counted on the line, so they are not missed. */
export function ActivityLog() {
  const [open, setOpen] = useState(false)
  const blocked = useActivity((s) => s.events.reduce((n, e) => n + (isBlocked(e) ? 1 : 0), 0))
  const held = useActivity((s) => s.events.reduce((n, e) => n + (isHeld(e) ? 1 : 0), 0))
  return (
    <details className="log" open={open} onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary>
        Activity log
        {blocked > 0 && <span className="chip log-blocked">{blocked} blocked</span>}
        {held > 0 && <span className="chip log-blocked">{held} held</span>}
      </summary>
      {open && <ActivityFeed />}
    </details>
  )
}
