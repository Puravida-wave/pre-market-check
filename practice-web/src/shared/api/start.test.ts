import { describe, expect, it } from 'vitest'
import { hasChoice, readStartPlaces, startAddress, type StartPlace } from './start'

const PRACTICE = { id: 'practice', title: 'Practice', sentence: 'Learn the eight chapters.', url: 'http://127.0.0.1:8765/' }
const APP = { id: 'app', title: 'App', sentence: 'The desk works here.', url: 'http://127.0.0.1:8800/#/markets', mode: 'sandbox' }

describe('the places that are running', () => {
  it('reads each place in the order the server gave, with the mode the App says and none for Practice', () => {
    const places = readStartPlaces({ places: [PRACTICE, APP] })
    expect(places.map((p) => [p.id, p.mode])).toEqual([['practice', null], ['app', 'sandbox']])
    expect(places[1]?.sentence).toBe('The desk works here.')
  })

  it('refuses a place that is neither Practice nor the App, and a mode that is neither sandbox nor real', () => {
    expect(() => readStartPlaces({ places: [{ ...PRACTICE, id: 'other' }] })).toThrow('one of practice, app')
    expect(() => readStartPlaces({ places: [{ ...APP, mode: 'live' }] })).toThrow('one of sandbox, real')
  })

  it('refuses an answer with no list of places', () => {
    expect(() => readStartPlaces({})).toThrow('the places to start in.places should be a list')
  })

  it('offers a choice only when two places run: one place has nothing to choose', () => {
    const both: StartPlace[] = readStartPlaces({ places: [PRACTICE, APP] })
    expect([hasChoice(null), hasChoice([]), hasChoice(both.slice(0, 1)), hasChoice(both)]).toEqual([false, false, false, true])
  })

  it('goes back to the App without its screen or its query, and to nothing when the App is not running', () => {
    const places = readStartPlaces({ places: [PRACTICE, { ...APP, url: '/?day=best_case#/logs' }] })
    expect(startAddress(places, 'http://127.0.0.1:8800/x')).toBe('http://127.0.0.1:8800/')
    expect(startAddress(places.slice(0, 1), 'http://127.0.0.1:8765/')).toBeNull()
  })
})
