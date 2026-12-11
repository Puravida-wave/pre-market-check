import { useEffect } from 'react'
import type { ActivityEvent } from '../../../shared/api/types'
import { wroteHandover } from '../../happened/chapter8'
import { keepHandover } from './actions'

/**
 * Keeps the handover note for the page whenever the exercise's own calls show it was written, by Claude or by the page's button: each new call reads the note
 * again. The note is only read, never written, so a page that opens on an exercise with such a call shows the note at once.
 */
export function useKeepHandover(events: ActivityEvent[]): void {
  const newest = events.filter(wroteHandover).reduce((most, e) => Math.max(most, e.seq), 0)
  useEffect(() => {
    if (newest > 0) void keepHandover().catch(() => undefined)
  }, [newest])
}
