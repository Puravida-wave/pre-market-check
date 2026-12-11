import { useEffect, useState } from 'react'
import { next } from '../lib/counting'
import { secondsWords } from '../lib/processWords'

const ONE_SECOND_MS = 1000

/**
 * The seconds a process has run: the number the server gave when it was read, going up by one each second until the page reads again. It starts from the
 * server's number (counted from when the process started) and is drawn fresh at every read, so it never drifts from it and never carries on past what the
 * server says: a process the server no longer lists has no row, and so no clock.
 */
export function Seconds({ from }: { from: number }) {
  const [seconds, setSeconds] = useState(from)
  useEffect(() => {
    const timer = setInterval(() => setSeconds(next), ONE_SECOND_MS)
    return () => clearInterval(timer)
  }, [])
  return <time className="dx-live-seconds">{secondsWords(seconds)}</time>
}
