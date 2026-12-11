import { describe, expect, it } from 'vitest'
import { keyedRows, keyedTexts, uniqueKeys } from './rowKeys'

describe('the keys of a list', () => {
  it('are the texts themselves, and for a text that comes again, the text and which time', () => {
    expect(uniqueKeys(['a', 'b', 'a', 'a'])).toEqual(['a', 'b', 'a#1', 'a#2'])
  })

  it('never give two rows the same key, even when a text is another text with a time on it', () => {
    const keys = uniqueKeys(['a', 'a', 'a#1'])
    expect(new Set(keys).size).toBe(3)
  })

  it('go with each row of a table, so that a row the server sends twice is still two rows', () => {
    const rows = [{ file: 'x.csv' }, { file: 'x.csv' }]
    expect(keyedRows(rows, (row) => row.file).map(({ key }) => key)).toEqual(['x.csv', 'x.csv#1'])
  })

  it('go with each line of a text', () => {
    expect(keyedTexts(['', '', 'a']).map(({ key, text }) => [key, text])).toEqual([['', ''], ['#1', ''], ['a', 'a']])
  })
})
