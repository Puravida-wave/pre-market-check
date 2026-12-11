import { describe, expect, it } from 'vitest'
import { pagesOf } from './pages'

describe('a list in pages', () => {
  it('is one empty page when the list is empty, so that the first page is always there to show', () => {
    expect(pagesOf([], 25)).toEqual([[]])
  })

  it('is one page when the list fits', () => {
    expect(pagesOf([1, 2, 3], 3)).toEqual([[1, 2, 3]])
  })

  it('is cut in the order of the list, and the last page holds what is left', () => {
    expect(pagesOf([1, 2, 3, 4, 5, 6, 7], 3)).toEqual([[1, 2, 3], [4, 5, 6], [7]])
  })

  it('does not make an empty page after a full one', () => {
    expect(pagesOf([1, 2, 3, 4], 2)).toEqual([[1, 2], [3, 4]])
  })
})
