import { useEffect, useState } from 'react'
import { clockOf } from '../../lib/clock'

/** How long the page says the server is back. The words are for the moment. */
const SAID_FOR_MS = 10_000

/**
 * Says, once, when the server answered again after the page lost it, and that what is shown was read again. The region is on the page from the start
 * and empty, so that the words that come into it are announced. The words are taken away after a while.
 */
export function ServerBack({ backAt }: { backAt: number | null }) {
  const [said, setSaid] = useState(false)
  useEffect(() => {
    if (backAt === null) return undefined
    setSaid(true)
    const timer = setTimeout(() => setSaid(false), SAID_FOR_MS)
    return () => clearTimeout(timer)
  }, [backAt])
  const words = said && backAt !== null ? `The server is back at ${clockOf(backAt)}. What you see was read again.` : ''
  return <p className="dx-back" role="status" aria-label="The server">{words}</p>
}
