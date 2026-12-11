import { act } from 'react'
import { describe, expect, it } from 'vitest'

describe('the mode the tests run in', () => {
  it('is the development build of React, whatever NODE_ENV the shell exports, so act() works', () => {
    expect(process.env.NODE_ENV).toBe('test')
    expect(() => act(() => undefined)).not.toThrow()
  })
})
