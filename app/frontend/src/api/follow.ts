import { useQueryClient, type QueryKey, type UseQueryResult } from '@tanstack/react-query'
import { useEffect, useRef } from 'react'

/** How often a followed run is read again, in seconds, for the sentence that says so: `FOLLOW_MS` in words (a test holds the two together). */
export const FOLLOW_SECONDS = 2

/**
 * Reads other things with a run. A screen that follows a run has one read that leads (`refetchInterval: whileOn(...)`, every 2 seconds while the run
 * works) and others that stand beside it with no interval of their own: when the lead has been read again, the others, the ones on screen, are read
 * again too. That is the one timer of the screen, so the readings never pile up, and what a hidden tab does not read, nothing reads.
 *
 * The first answer of the lead is not a reason: the screen reads the others for itself. After it, the others are read when the run works, and once
 * more when the lead says it has ended, so that what is on screen is how it ended. Leaving the screen takes the lead's timer with it.
 *
 * @param lead   the read that carries the interval
 * @param on     whether a lead's answer says the run works
 * @param along  the keys of the reads to read again with it
 */
export function useReadAlong<Data>(lead: UseQueryResult<Data>, on: (data: Data) => boolean, along: readonly QueryKey[]): void {
  const queryClient = useQueryClient()
  const before = useRef<boolean | null>(null)
  const latest = useRef({ on, along })
  useEffect(() => {
    latest.current = { on, along }
  })
  useEffect(() => {
    if (lead.data === undefined) return
    const now = latest.current.on(lead.data)
    const was = before.current
    before.current = now
    if (was === null || !(was || now)) return
    for (const queryKey of latest.current.along) void queryClient.refetchQueries({ queryKey, type: 'active' }, { cancelRefetch: false })
  }, [lead.data, lead.dataUpdatedAt, queryClient])
}

/**
 * Reads once more when what a screen follows ends. While `on` is true the screen reads by its own interval; the moment it turns false the interval is
 * gone, and the last reading may be from before the end. This reads once then, without stopping a reading that is under way.
 */
export function useReadOnceAtTheEnd(on: boolean, read: () => void): void {
  const was = useRef(on)
  const latest = useRef(read)
  useEffect(() => {
    latest.current = read
  })
  useEffect(() => {
    if (was.current && !on) latest.current()
    was.current = on
  }, [on])
}
