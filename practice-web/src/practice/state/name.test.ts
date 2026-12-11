import { act, cleanup, renderHook } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { lastName, rememberName, useName } from './name'

beforeEach(() => sessionStorage.clear())
afterEach(cleanup)

describe('the name a person typed last', () => {
  it('is empty before anybody has typed one: no name is made up', () => {
    expect(lastName()).toBe('')
    expect(renderHook(() => useName()).result.current[0]).toBe('')
  })

  it('is kept for the session, and a field starts with it', () => {
    rememberName('Ana Ruiz')
    expect(sessionStorage.getItem('pm-name')).toBe('Ana Ruiz')
    expect(lastName()).toBe('Ana Ruiz')
    expect(renderHook(() => useName()).result.current[0]).toBe('Ana Ruiz')
  })

  it('follows what is typed, and the next field starts with that', () => {
    const first = renderHook(() => useName())
    act(() => first.result.current[1]('Ben Okoye'))
    expect(first.result.current[0]).toBe('Ben Okoye')
    expect(renderHook(() => useName()).result.current[0]).toBe('Ben Okoye')
  })
})
