import { useEffect, useLayoutEffect, useRef, useState, type RefObject } from 'react'

/** How the lines follow the newest, and what the person who scrolled up has not seen. */
export interface Following {
  /** The box that scrolls the lines. */
  box: RefObject<HTMLDivElement | null>
  /** A mark at the foot of the lines: whether it is in view is the browser's to say. */
  foot: RefObject<HTMLSpanElement | null>
  /** The id of the newest entry when the person scrolled up, or null while the box follows the newest. */
  heldAt: string | null
  /** Back to the newest entry: the box follows it again. */
  jump: () => void
}

/**
 * Keeps the newest line in view until the person scrolls up, then holds still: what the browser says of the mark at the foot of the lines is the only
 * sign (an observer; the page works out no position of its own), so a person at the foot follows and a person who scrolled up is left where they are.
 * With no observer to ask, the box follows. `newest` is the id of the newest entry, to say what had come when the person scrolled up.
 */
export function useFollowing(newest: string | null): Following {
  const box = useRef<HTMLDivElement>(null)
  const foot = useRef<HTMLSpanElement>(null)
  const latest = useRef(newest)
  const [heldAt, setHeldAt] = useState<string | null>(null)
  useEffect(() => {
    latest.current = newest
  })
  useEffect(() => {
    const mark = foot.current
    if (mark === null || typeof IntersectionObserver === 'undefined') return undefined
    const watch = new IntersectionObserver((entries) => {
      const [entry] = entries
      if (entry !== undefined) setHeldAt(entry.isIntersecting ? null : latest.current)
    }, { root: box.current })
    watch.observe(mark)
    return () => watch.disconnect()
  }, [])
  useLayoutEffect(() => {
    const element = box.current
    if (element !== null && heldAt === null) element.scrollTop = element.scrollHeight
  }, [newest, heldAt])
  const jump = () => {
    const element = box.current
    if (element !== null) element.scrollTop = element.scrollHeight
  }
  return { box, foot, heldAt, jump }
}
