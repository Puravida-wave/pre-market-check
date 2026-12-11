import { plural } from '@shared/lib/format'
import { useEffect, useRef, useState } from 'react'
import type { Entry } from '../../../api/live'
import { entryWords } from './liveWords'
import { newSince } from './newSince'

/** How often what is new is said to a screen reader, at most, in milliseconds: the lines come every second, and each is not read out as it comes. */
export const ANNOUNCE_MS = 5000

/** What is new, in a sentence: how many lines came, and the newest of them in the server's words. */
const announcedOf = (fresh: readonly Entry[]): string => {
  const newest = fresh.at(-1)
  return newest === undefined ? '' : `${plural(fresh.length, 'new line')}. Latest: ${entryWords(newest)}`
}

/**
 * What a screen reader is told of the log: nothing of the lines as they come (each would be read out, and a process that prints often would flood it),
 * but, at most every 5 seconds and only when something came, how many lines are new and the newest of them. What is there when the log first has lines
 * is not news. The lines themselves stay in the log for a person to read through, line by line.
 */
export function useAnnouncement(entries: readonly Entry[]): string {
  const [said, setSaid] = useState('')
  const latest = useRef(entries)
  const told = useRef<string | null>(null)
  useEffect(() => {
    latest.current = entries
    const newest = entries.at(-1)
    if (told.current === null && newest !== undefined) told.current = newest.id
  }, [entries])
  useEffect(() => {
    const timer = setInterval(() => {
      const known = told.current
      const fresh = known === null ? [] : newSince(latest.current, known)
      const newest = fresh.at(-1)
      if (newest === undefined) return
      told.current = newest.id
      setSaid(announcedOf(fresh))
    }, ANNOUNCE_MS)
    return () => clearInterval(timer)
  }, [])
  return said
}
