import { act, renderHook } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { dayOfAddress, pickDay, useDay } from './day'

const open = (address: string) => window.history.replaceState(null, '', address)

afterEach(() => open('/'))

describe('the day an address asks for', () => {
  it.each([
    ['?day=best_case', 'best_case'],
    ['?a=1&day=worst_case&b=2', 'worst_case'],
    ['?day=', undefined],
    ['?other=1', undefined],
    ['', undefined],
  ])('is read from %j as %j: no day is the day the desk opened on', (search, day) => {
    expect(dayOfAddress(search)).toBe(day)
  })
})

describe('the open day', () => {
  it('is the one the address asks for', () => {
    open('/?day=sample_day#/sources')
    expect(renderHook(() => useDay()).result.current).toBe('sample_day')
  })

  it('is none when the address names none', () => {
    open('/#/today')
    expect(renderHook(() => useDay()).result.current).toBeUndefined()
  })

  it('changes in the address and in every part that reads it when a person picks another, and the rest of the address stays as it is', () => {
    open('/?mode=x&day=sample_day#/run/trigger')
    const first = renderHook(() => useDay())
    const second = renderHook(() => useDay())
    const before = window.history.length
    act(() => pickDay('worst_case'))
    expect(first.result.current).toBe('worst_case')
    expect(second.result.current).toBe('worst_case')
    expect(window.location.search).toBe('?mode=x&day=worst_case')
    expect(window.location.hash).toBe('#/run/trigger')
    expect(window.history.length).toBe(before)
  })

  it('follows the address when the browser moves through its history', () => {
    open('/?day=sample_day')
    const read = renderHook(() => useDay())
    act(() => {
      open('/?day=best_case')
      window.dispatchEvent(new PopStateEvent('popstate'))
    })
    expect(read.result.current).toBe('best_case')
  })
})
