import { act, cleanup, renderHook } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { ActivityEvent } from '../../../shared/api/types'
import { activityStore } from '../../state/live'
import { forgetSince, useSince } from './since'

/** The time of the call with a number, as the app that is running wrote it. */
const at = (seq: number): string => `2026-11-04T07:50:${String(seq).padStart(2, '0')}Z`
const ev = (seq: number, ts = at(seq)): ActivityEvent => ({
  seq, ts, source: 'hook', actor: 'agent', kind: 'read', text: `read inputs/practice/file_${seq}.csv`, detail: null, blocked: false, scenario: 'practice',
})
/** The time of the call with a number in the log of an app that ran before this one: the same numbers, an hour earlier. */
const before = (seq: number): string => `2026-11-04T06:50:${String(seq).padStart(2, '0')}Z`
/** A mark as the page keeps it for the visit: the number of a call, and beside it the time of that call. */
const keep = (key: string, seq: number, ts = at(seq)) => {
  sessionStorage.setItem(`pm-since-${key}`, String(seq))
  sessionStorage.setItem(`pm-since-at-${key}`, ts)
}
/** What is kept for an exercise: the number and the time, as the browser holds them. */
const keptFor = (key: string) => [sessionStorage.getItem(`pm-since-${key}`), sessionStorage.getItem(`pm-since-at-${key}`)]
const put = (events: ActivityEvent[], status: 'loading' | 'ready' | 'error' = 'ready') => act(() => activityStore.set({ events, status, error: status === 'error' ? 'The server did not answer.' : null }))

beforeEach(() => {
  sessionStorage.clear()
  activityStore.set({ events: [], status: 'loading', error: null })
})
afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  sessionStorage.clear()
  activityStore.set({ events: [], status: 'loading', error: null })
})

describe('the mark of an exercise', () => {
  it('is null while the log has not been read, and nothing is kept', () => {
    const { result } = renderHook(() => useSince('1.1'))
    expect(result.current).toBeNull()
    expect(sessionStorage.getItem('pm-since-1.1')).toBeNull()
  })

  it('is the number of the newest call on record, once the log has been read, and is kept for the visit', () => {
    const { result } = renderHook(() => useSince('1.1'))
    put([ev(3), ev(7), ev(12)])
    expect(result.current).toBe(12)
    expect(sessionStorage.getItem('pm-since-1.1')).toBe('12')
  })

  it('is 0 when the log has been read and holds nothing, so every call after it belongs to the exercise', () => {
    const { result } = renderHook(() => useSince('1.1'))
    put([])
    expect(result.current).toBe(0)
    expect(sessionStorage.getItem('pm-since-1.1')).toBe('0')
  })

  it('is kept under two names: its number, and beside it the time of the call with that number', () => {
    renderHook(() => useSince('1.1'))
    put([ev(3), ev(7), ev(12)])
    expect(keptFor('1.1')).toEqual(['12', at(12)])
    expect(Object.keys(sessionStorage).sort()).toEqual(['pm-since-1.1', 'pm-since-at-1.1'])
  })

  it('is kept with no time when it was taken before any call: the log held nothing', () => {
    renderHook(() => useSince('1.1'))
    put([])
    expect(keptFor('1.1')).toEqual(['0', ''])
  })

  it('is null while the log could not be read, and nothing is kept, until the log is read: then the mark is taken', () => {
    const { result } = renderHook(() => useSince('1.1'))
    put([], 'error')
    expect(result.current).toBeNull()
    expect(sessionStorage.getItem('pm-since-1.1')).toBeNull()   // not 0: an empty log that failed says nothing about what came before
    put([ev(5), ev(9)], 'ready')   // the old log arrives whole
    expect(result.current).toBe(9)
    expect(sessionStorage.getItem('pm-since-1.1')).toBe('9')
    expect(keptFor('1.1')).toEqual(['9', at(9)])
  })

  it('is taken at once when the log was read before the exercise was opened', () => {
    put([ev(5), ev(9)])
    const { result } = renderHook(() => useSince('2.1'))
    expect(result.current).toBe(9)
  })

  it('does not move when later calls come in: it is where the exercise began', () => {
    put([ev(5), ev(9)])
    const { result } = renderHook(() => useSince('1.1'))
    put([ev(5), ev(9), ev(10), ev(11)])
    expect(result.current).toBe(9)
    expect(sessionStorage.getItem('pm-since-1.1')).toBe('9')
  })

  it('does not move when the store goes from loading to ready with the calls already on record', () => {
    const { result } = renderHook(() => useSince('1.1'))
    put([ev(4)], 'loading')
    expect(result.current).toBeNull()
    put([ev(4), ev(6)])
    expect(result.current).toBe(6)
    put([ev(4), ev(6), ev(8)])
    expect(result.current).toBe(6)
  })

  it('is kept when the person leaves the exercise and comes back, whatever was done meanwhile', () => {
    put([ev(5), ev(9)])
    const first = renderHook(() => useSince('1.1'))
    expect(first.result.current).toBe(9)
    first.unmount()
    put([ev(5), ev(9), ev(10), ev(14)])
    const again = renderHook(() => useSince('1.1'))
    expect(again.result.current).toBe(9)
  })

  it('is read from what was kept, before the log has been read', () => {
    keep('1.1', 7)
    const { result } = renderHook(() => useSince('1.1'))
    expect(result.current).toBe(7)
  })

  it('is not read from a number kept without the time of its call: that is no mark, and one is taken when the log is read', () => {
    sessionStorage.setItem('pm-since-1.1', '7')
    const { result } = renderHook(() => useSince('1.1'))
    expect(result.current).toBeNull()
    put([ev(5), ev(7), ev(9)], 'loading')
    expect(result.current).toBeNull()
    put([ev(5), ev(7), ev(9)])   // the log holds call 7, and still the number alone is not trusted
    expect(result.current).toBe(9)
    expect(keptFor('1.1')).toEqual(['9', at(9)])
  })

  it('stands when the log holds its call, with the same number and the same time', () => {
    keep('1.1', 9)
    keep('1.3', 5)
    const newest = renderHook(() => useSince('1.1'))
    const earlier = renderHook(() => useSince('1.3'))
    put([ev(5), ev(9)])
    expect(newest.result.current).toBe(9)
    expect(earlier.result.current).toBe(5)
    expect(keptFor('1.1')).toEqual(['9', at(9)])
    expect(keptFor('1.3')).toEqual(['5', at(5)])
  })

  it('is taken again at the newest call when the log holds its number with another time: the app was started again, and its count has passed the mark', () => {
    keep('1.1', 9, before(9))
    const { result } = renderHook(() => useSince('1.1'))
    expect(result.current).toBe(9)   // the log has not been read: nothing says it is stale
    put([ev(1), ev(5), ev(9), ev(12)])
    expect(result.current).toBe(12)
    expect(keptFor('1.1')).toEqual(['12', at(12)])
    put([ev(1), ev(5), ev(9), ev(12), ev(13)])
    expect(result.current).toBe(12)   // taken once: a later call does not move it
  })

  it('is taken again when the call with its number is the newest of the log and has another time', () => {
    keep('1.1', 9, before(9))
    const { result } = renderHook(() => useSince('1.1'))
    put([ev(5), ev(9)])
    expect(result.current).toBe(9)   // the same number, of this app's own call
    expect(keptFor('1.1')).toEqual(['9', at(9)])
  })

  it('is taken again at the newest call, and kept, when the one kept is above every call on record: the app was started again and counts from one', () => {
    keep('1.1', 40, before(40))
    const { result } = renderHook(() => useSince('1.1'))
    expect(result.current).toBe(40)   // the log has not been read: nothing says it is stale
    put([ev(1), ev(2), ev(3)])
    expect(result.current).toBe(3)
    expect(keptFor('1.1')).toEqual(['3', at(3)])
    put([ev(1), ev(2), ev(3), ev(4)])
    expect(result.current).toBe(3)   // taken once: a later call does not move it
  })

  it('is taken again when the log does not hold its number, among the calls it does hold', () => {
    keep('1.1', 7)
    const { result } = renderHook(() => useSince('1.1'))
    put([ev(5), ev(9), ev(12)])
    expect(result.current).toBe(12)
    expect(keptFor('1.1')).toEqual(['12', at(12)])
  })

  it('stands when it is below the oldest call the log holds: the call it names is too old to compare', () => {
    keep('1.1', 4)
    const { result } = renderHook(() => useSince('1.1'))
    put([ev(5), ev(9), ev(12)])
    expect(result.current).toBe(4)
    expect(keptFor('1.1')).toEqual(['4', at(4)])
  })

  it('stands at 0, taken before any call, whatever the log holds by then', () => {
    keep('1.1', 0, '')
    const { result } = renderHook(() => useSince('1.1'))
    put([ev(1), ev(2), ev(3)])
    expect(result.current).toBe(0)
    expect(keptFor('1.1')).toEqual(['0', ''])
    cleanup()
    keep('1.3', 0, '')
    const empty = renderHook(() => useSince('1.3'))
    put([])
    expect(empty.result.current).toBe(0)
    expect(keptFor('1.3')).toEqual(['0', ''])
  })

  it('is taken again at 0, with no time, when the log holds nothing and the one kept is above 0', () => {
    keep('1.1', 7)
    const { result } = renderHook(() => useSince('1.1'))
    put([])
    expect(result.current).toBe(0)
    expect(keptFor('1.1')).toEqual(['0', ''])
  })

  it('is taken again at once when the log was read before the exercise was opened', () => {
    keep('2.1', 40, before(40))
    keep('2.2', 2, before(2))
    put([ev(1), ev(2), ev(3)])
    const above = renderHook(() => useSince('2.1'))
    expect(above.result.current).toBe(3)
    expect(keptFor('2.1')).toEqual(['3', at(3)])
    const passed = renderHook(() => useSince('2.2'))
    expect(passed.result.current).toBe(3)
    expect(keptFor('2.2')).toEqual(['3', at(3)])
  })

  it('stands unchecked while the log is still being read, even above what has been read so far, or at a call read with another time', () => {
    keep('1.1', 40)
    keep('1.3', 2, before(2))
    const above = renderHook(() => useSince('1.1'))
    const other = renderHook(() => useSince('1.3'))
    put([ev(1), ev(2)], 'loading')
    expect(above.result.current).toBe(40)
    expect(other.result.current).toBe(2)
    expect(keptFor('1.1')).toEqual(['40', at(40)])
    expect(keptFor('1.3')).toEqual(['2', before(2)])
    put([ev(1), ev(2), ev(38), ev(40), ev(41)])   // read whole: call 40 is there with its time, and call 2 is another app's
    expect(above.result.current).toBe(40)
    expect(keptFor('1.1')).toEqual(['40', at(40)])
    expect(other.result.current).toBe(41)
    expect(keptFor('1.3')).toEqual(['41', at(41)])
  })

  it('stands unchecked while the log could not be read, and none is taken', () => {
    keep('1.1', 40)
    keep('1.2', 2, before(2))
    const above = renderHook(() => useSince('1.1'))
    const other = renderHook(() => useSince('1.2'))
    const none = renderHook(() => useSince('1.3'))
    put([ev(1), ev(2)], 'error')
    expect(above.result.current).toBe(40)
    expect(keptFor('1.1')).toEqual(['40', at(40)])   // not taken again at 2: a log that failed says nothing
    expect(other.result.current).toBe(2)
    expect(keptFor('1.2')).toEqual(['2', before(2)])
    expect(none.result.current).toBeNull()
    expect(keptFor('1.3')).toEqual([null, null])
  })

  it('is its own for each exercise', () => {
    put([ev(5), ev(9)])
    const first = renderHook(() => useSince('1.1'))
    put([ev(5), ev(9), ev(10)])
    const second = renderHook(() => useSince('1.3'))
    expect(first.result.current).toBe(9)
    expect(second.result.current).toBe(10)
    expect(sessionStorage.getItem('pm-since-1.1')).toBe('9')
    expect(sessionStorage.getItem('pm-since-1.3')).toBe('10')
    expect(keptFor('1.1')).toEqual(['9', at(9)])
    expect(keptFor('1.3')).toEqual(['10', at(10)])
  })

  it('is taken again for the exercise the person goes to, in the same mounted page', () => {
    put([ev(5), ev(9)])
    const { result, rerender } = renderHook(({ key }) => useSince(key), { initialProps: { key: '1.1' } })
    expect(result.current).toBe(9)
    put([ev(5), ev(9), ev(12)])
    rerender({ key: '1.3' })
    expect(result.current).toBe(12)
    rerender({ key: '1.1' })
    expect(result.current).toBe(9)
  })

  it('stands when the person comes back to an exercise in the same mounted page, after calls were made in another one', () => {
    put([ev(5), ev(9)])
    const { result, rerender } = renderHook(({ key }) => useSince(key), { initialProps: { key: '1.1' } })
    expect(result.current).toBe(9)
    put([ev(5), ev(9), ev(10), ev(11)])   // the work of 1.1
    rerender({ key: '1.3' })
    expect(result.current).toBe(11)
    put([ev(5), ev(9), ev(10), ev(11), ev(12), ev(13)])   // the work of 1.3
    rerender({ key: '1.1' })
    expect(result.current).toBe(9)   // the log holds call 9 with the time kept for it: calls 10 and 11 are still the work of 1.1
    expect(keptFor('1.1')).toEqual(['9', at(9)])
    rerender({ key: '1.3' })
    expect(result.current).toBe(11)
    expect(keptFor('1.3')).toEqual(['11', at(11)])
  })

  it('stands for an exercise opened in the same mounted page with a mark kept from earlier in the visit, when the page was opened on another one', () => {
    keep('1.1', 5)
    put([ev(5), ev(9)])
    const { result, rerender } = renderHook(({ key }) => useSince(key), { initialProps: { key: '1.3' } })
    expect(result.current).toBe(9)
    rerender({ key: '1.1' })
    expect(result.current).toBe(5)   // call 5 is in the log with the time kept for it
    expect(keptFor('1.1')).toEqual(['5', at(5)])
  })

  it('never gives the mark of the exercise shown before, not even on the first render for the new one: it gives what was kept for the new one, or null', () => {
    put([ev(5), ev(9)])
    const seen: (number | null)[] = []
    const { rerender } = renderHook(({ key }) => { const mark = useSince(key); seen.push(mark); return mark }, { initialProps: { key: '1.1' } })
    expect(seen[seen.length - 1]).toBe(9)
    // A new exercise, nothing kept for it, and the log has moved on: every value rendered for it is null or its own mark, never 1.1's 9.
    put([ev(5), ev(9), ev(12)])
    const before = seen.length
    rerender({ key: '1.3' })
    const forNew = seen.slice(before)
    expect(forNew.length).toBeGreaterThan(0)
    expect(forNew[0]).toBeNull()
    expect(forNew.every((mark) => mark === null || mark === 12)).toBe(true)
    expect(forNew[forNew.length - 1]).toBe(12)
    // Back to one that was kept: its own mark from the first render on.
    const back = seen.length
    rerender({ key: '1.1' })
    expect(seen.slice(back).length).toBeGreaterThan(0)
    expect(seen.slice(back).every((mark) => mark === 9)).toBe(true)
    // To one that was kept, though never opened in this page: the kept one on the first render.
    keep('2.1', 4)
    const last = seen.length
    rerender({ key: '2.1' })
    expect(seen.slice(last).length).toBeGreaterThan(0)
    expect(seen.slice(last).every((mark) => mark === 4)).toBe(true)
  })

  it('still gives the mark for the page when the browser will not keep it', () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw new Error('blocked') })
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('blocked') })
    put([ev(5), ev(9)])
    const { result } = renderHook(() => useSince('1.1'))
    expect(result.current).toBe(9)
    put([ev(5), ev(9), ev(10)])
    expect(result.current).toBe(9)
  })
})

describe('forgetSince', () => {
  it('clears the mark of every exercise, and nothing else that is kept', () => {
    put([ev(5), ev(9)])
    renderHook(() => useSince('1.1'))
    renderHook(() => useSince('6.3'))
    sessionStorage.setItem('pm-name', 'Ana Ruiz')
    expect(sessionStorage.getItem('pm-since-6.3')).toBe('9')
    expect(keptFor('6.3')).toEqual(['9', at(9)])
    forgetSince()
    expect(sessionStorage.getItem('pm-since-1.1')).toBeNull()
    expect(sessionStorage.getItem('pm-since-6.3')).toBeNull()
    expect(keptFor('1.1')).toEqual([null, null])   // the number and the time of its call
    expect(keptFor('6.3')).toEqual([null, null])
    expect(Object.keys(sessionStorage)).toEqual(['pm-name'])
    expect(sessionStorage.getItem('pm-name')).toBe('Ana Ruiz')
  })

  it('lets the next time an exercise is opened take a new mark, where the log is by then', () => {
    put([ev(5), ev(9)])
    const first = renderHook(() => useSince('1.1'))
    expect(first.result.current).toBe(9)
    first.unmount()
    forgetSince()
    put([ev(5), ev(9), ev(10), ev(11)])
    const again = renderHook(() => useSince('1.1'))
    expect(again.result.current).toBe(11)
  })

  it('does nothing, and does not fail, when nothing was kept or the browser will not clear it', () => {
    expect(() => forgetSince()).not.toThrow()
    keep('1.1', 3)
    vi.spyOn(Storage.prototype, 'removeItem').mockImplementation(() => { throw new Error('blocked') })
    expect(() => forgetSince()).not.toThrow()
  })
})
