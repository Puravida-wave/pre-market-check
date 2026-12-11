import { act } from '@testing-library/react'
import { vi } from 'vitest'

/** How late a held answer comes: longer than any test lasts, so only `tick` can bring it, however slow the machine is. */
export const LATE_MS = 30_000

/**
 * Let `ms` of fake time pass, inside act, and then let what that time started finish. TanStack Query tells its observers on a zero timer one step after
 * a read ends, and a fake clock puts a zero timer set while it moves one millisecond ahead, so the clock is moved that millisecond too: a moment read
 * after `tick` is at most 1 ms later than the time that was asked for.
 */
export async function tick(ms: number): Promise<void> {
  await act(() => vi.advanceTimersByTimeAsync(ms))
  await act(() => vi.advanceTimersByTimeAsync(1))
}
