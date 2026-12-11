import { useEffect, useState } from 'react'
import type { ActivityEvent } from '../../../shared/api/types'
import { useActivity } from '../../state/live'

const PREFIX = 'pm-since-'
/** Beside each mark, the time of the call it names. */
const AT = `${PREFIX}at-`

/** Where an exercise began: the number of the newest call on record then, and that call's time. */
interface Mark {
  seq: number
  ts: string
}

/** The mark kept for an exercise in this visit. One kept without its call's time cannot be told from another feed's, so it is not a mark. */
function kept(key: string): Mark | null {
  try {
    const seq = window.sessionStorage.getItem(PREFIX + key)
    const ts = window.sessionStorage.getItem(AT + key)
    return seq === null || ts === null ? null : { seq: Number(seq), ts }
  } catch {
    return null
  }
}

/**
 * Whether a kept mark is of this log: the call it names is still that call, with the same number and the same time. Before any call (0) there is
 * nothing to compare, and a call older than everything the log holds cannot be compared either: both stand. A number the log has not reached, or one
 * it holds with another time, is from before the app was started again.
 */
function stands(held: Mark, events: ActivityEvent[]): boolean {
  if (held.seq === 0) return true
  const call = events.find((e) => e.seq === held.seq)
  if (call) return call.ts === held.ts
  return events.length > 0 && held.seq < events[0]!.seq
}

/**
 * The number of the newest call on record when a person first opened this exercise in this visit. A call with a higher number was made since, so it
 * belongs to this exercise. Anything before it is an earlier session's, and is never shown as this exercise's work. Null until the log has been read.
 * The mark is kept for the visit, so coming back to an exercise still shows what was done in it.
 *
 * The app counts its calls from one again when it is started again, so a kept mark is checked against the log once the log is read, and one that is
 * not of this log is taken again. A log still being read, or one that could not be read, says nothing about what came before: no mark is taken from
 * it, and a kept one stands unchecked.
 */
export function useSince(key: string): number | null {
  const ready = useActivity((s) => s.status === 'ready')
  const events = useActivity((s) => s.events)
  // The mark taken on this page, for a browser that keeps none: it lasts until another exercise is opened.
  const [taken, setTaken] = useState<{ key: string; seq: number } | null>(null)
  const held = kept(key)
  const good = held !== null && (!ready || stands(held, events)) ? held.seq : null
  const here = taken !== null && taken.key === key ? taken.seq : null
  const missing = ready && good === null && here === null
  useEffect(() => {
    if (!missing) return
    const newest = events.length ? events[events.length - 1]! : null
    try {
      window.sessionStorage.setItem(PREFIX + key, String(newest ? newest.seq : 0))
      window.sessionStorage.setItem(AT + key, newest ? newest.ts : '')
    } catch {
      // The mark lasts for this page only.
    }
    setTaken({ key, seq: newest ? newest.seq : 0 })
    // The newest call is read once, when the exercise has no mark: a later call must not move it.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, missing])
  return good ?? here
}

/** Start again: forget where every exercise began. */
export function forgetSince(): void {
  try {
    Object.keys(window.sessionStorage).filter((k) => k.startsWith(PREFIX)).forEach((k) => window.sessionStorage.removeItem(k))
  } catch {
    // Nothing was kept.
  }
}
