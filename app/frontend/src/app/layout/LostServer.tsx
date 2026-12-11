import { clockOf } from '../../lib/clock'

/** Said once, as soon as the page cannot reach the server, and kept until it can. A screen reader hears it at once. */
export function LostServer({ lostAt }: { lostAt: number }) {
  return (
    <p className="dx-lost" role="alert">
      This page lost the server at {clockOf(lostAt)}. What you see is from then.
    </p>
  )
}
