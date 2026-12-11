import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { useApi } from './context'
import { isServerLost } from './errors'
import { keys } from './keys'
import { versionQuery } from './version'

/** What the watch has seen of the server so far: the last version, and whether the server is lost now. */
interface Seen {
  version: string | null
  lost: boolean
}

const START: Seen = { version: null, lost: false }

/**
 * A poll answered. The version is compared with the one of the data the page holds when it holds any, and else with the last answer, so a day that
 * moved between the page's read and its first poll is read again. A server that was lost and answers again is read again whatever the version says,
 * because it may have been started again.
 */
function afterAnswer(seen: Seen, version: string, held: string | null): { seen: Seen; reread: boolean; back: boolean } {
  const before = held ?? seen.version
  const back = seen.lost
  return { seen: { version, lost: false }, reread: back || (before !== null && version !== before), back }
}

/** A poll failed: the server is lost (said once, until it answers), or it answered with a refusal, which is not a lost server. */
function afterFailure(seen: Seen, error: Error): { seen: Seen; newlyLost: boolean; refusal: string | null } {
  if (!isServerLost(error)) return { seen, newlyLost: false, refusal: error.message }
  return { seen: { ...seen, lost: true }, newlyLost: !seen.lost, refusal: null }
}

/** What the page says of the server, in the page's own words and clock. */
export interface ServerWatch {
  /** When the page lost the server (the page's clock), or null while it has it. */
  lostAt: number | null
  /** When the server answered again after it was lost, or null when it was not lost or is lost again. */
  backAt: number | null
  /** The server's own sentence when it answered the poll with a refusal, which is not a lost server. Null while the poll is answered. */
  refusal: string | null
}

const QUIET: ServerWatch = { lostAt: null, backAt: null, refusal: null }

interface WatchOptions {
  /** The day to watch. Without one, the day the desk opened on. */
  day?: string
  /** The version of the data the page holds, or null when it holds none: the first poll is compared with it. */
  held?: () => string | null
}

/**
 * Watches the server. Every poll of GET /version that shows the day moved marks everything the screens read out of date, so the ones on show are read
 * again; a poll that cannot reach the server says when the page lost it, so what it shows can be marked old.
 */
export function useServerWatch({ day, held }: WatchOptions): ServerWatch {
  const queryClient = useQueryClient()
  const poll = useQuery(versionQuery(useApi(), day))
  const [watch, setWatch] = useState<ServerWatch>(QUIET)
  const seen = useRef<Seen>(START)
  const holding = useRef(held)

  useEffect(() => {
    holding.current = held
  })
  useEffect(() => {
    seen.current = START
  }, [day])
  useEffect(() => {
    if (poll.data === undefined) return
    const step = afterAnswer(seen.current, poll.data, holding.current?.() ?? null)
    seen.current = step.seen
    setWatch((was) => ({ lostAt: null, backAt: step.back ? Date.now() : was.backAt, refusal: null }))
    if (step.reread) void queryClient.invalidateQueries({ queryKey: keys.desk })
  }, [poll.data, poll.dataUpdatedAt, queryClient])
  useEffect(() => {
    if (poll.error === null) return
    const step = afterFailure(seen.current, poll.error)
    seen.current = step.seen
    setWatch((was) => ({ lostAt: step.newlyLost ? Date.now() : (was.lostAt ?? null), backAt: null, refusal: step.refusal }))
  }, [poll.error, poll.errorUpdatedAt])
  return watch
}
