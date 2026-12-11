import { act, renderHook } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { hashReader } from './hashReader'

interface Place {
  hash: string
}

const place = (hash: string): Place => ({ hash })

const goTo = (hash: string): void => {
  act(() => {
    window.location.hash = hash
    window.dispatchEvent(new HashChangeEvent('hashchange'))
  })
}

afterEach(() => {
  window.location.hash = ''
})

describe('a hook made by hashReader reads the address of the page', () => {
  it('gives what the reader makes of the address now', () => {
    window.location.hash = '#/board'
    const { result } = renderHook(hashReader(place))
    expect(result.current).toEqual({ hash: '#/board' })
  })

  it('follows the address when it changes', () => {
    const { result } = renderHook(hashReader(place))
    goTo('#/waiting')
    expect(result.current).toEqual({ hash: '#/waiting' })
    goTo('#/logs')
    expect(result.current).toEqual({ hash: '#/logs' })
  })

  it('gives the same object for the same address, so that nothing is drawn again for nothing', () => {
    window.location.hash = '#/board'
    const { result, rerender } = renderHook(hashReader(place))
    const first = result.current
    rerender()
    expect(result.current).toBe(first)
  })

  it('reads the address once for each address, however many times it is asked', () => {
    const asked: string[] = []
    const hook = hashReader((hash: string) => {
      asked.push(hash)
      return hash
    })
    window.location.hash = '#/board'
    const { rerender } = renderHook(hook)
    rerender()
    rerender()
    expect(asked).toEqual(['#/board'])
  })

  it('stops listening when the page that used it is gone', () => {
    const asked: string[] = []
    const hook = hashReader((hash: string) => {
      asked.push(hash)
      return hash
    })
    const { unmount } = renderHook(hook)
    unmount()
    window.location.hash = '#/later'
    window.dispatchEvent(new HashChangeEvent('hashchange'))
    expect(asked).not.toContain('#/later')
  })
})
