import { vi } from 'vitest'
import { FOLLOW_MS } from '../api/polling'

/**
 * Watches the timers of a followed run: the intervals of 2 seconds that were set and not cleared since this was called. React and TanStack keep no
 * other interval of this length. Restore the spies with `vi.restoreAllMocks()` when the test is over.
 */
export function watchTheFollow(): () => number {
  const started = vi.spyOn(globalThis, 'setInterval')
  const cleared = vi.spyOn(globalThis, 'clearInterval')
  return () => {
    const ours = started.mock.calls.flatMap((args, at) => (args[1] === FOLLOW_MS ? [started.mock.results[at]?.value] : []))
    const gone = cleared.mock.calls.map((args) => args[0])
    return ours.filter((timer) => !gone.includes(timer)).length
  }
}
