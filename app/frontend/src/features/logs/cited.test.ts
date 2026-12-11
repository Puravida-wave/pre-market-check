import { describe, expect, it } from 'vitest'
import { citedRowsOf, sourceOf } from './sourceOf'

/** What the server records for a check item: the rows it cites, as a list, each with its file, its line and its fields as they arrived. */
const CITED = [
  { file: 'trading_hours.csv', line: 6, fields: { Env: 'PROD', Region: 'EU' } },
  { file: 'alerts_check.csv', line: 3, fields: { Alert: 'ENG-003' } },
]

describe('the file a row says it was read from, when it cites rows as a list', () => {
  it('takes the first cited row that names a file, with its line', () => {
    expect(sourceOf(CITED)).toEqual({ file: 'trading_hours.csv', line: 6 })
    expect(sourceOf([{ note: 'no file here' }, { file: 'alerts_check.csv' }])).toEqual({ file: 'alerts_check.csv', line: null })
  })

  it('has none for a list that cites no file, or an empty list', () => {
    expect(sourceOf([])).toBeNull()
    expect(sourceOf([{ line: 2 }, 'trading_hours.csv'])).toBeNull()
  })
})

describe('the rows a row read, as the server recorded them', () => {
  it('lists each cited row with its file, its line and its fields, as text as it came', () => {
    expect(citedRowsOf(CITED)).toEqual([
      { file: 'trading_hours.csv', line: 6, fields: [['Env', 'PROD'], ['Region', 'EU']] },
      { file: 'alerts_check.csv', line: 3, fields: [['Alert', 'ENG-003']] },
    ])
  })

  it('takes one record that names a file as one cited row, and fields that are not text as their JSON', () => {
    expect(citedRowsOf({ file: 'a.csv', line: 2, fields: { Open: 8, Valid: true, Gap: null, Parts: [1, 2] } })).toEqual([
      { file: 'a.csv', line: 2, fields: [['Open', '8'], ['Valid', 'true'], ['Gap', 'null'], ['Parts', '[1,2]']] },
    ])
  })

  it('takes the other keys of a row as its fields when it has no `fields`, and has no line when the row names none', () => {
    expect(citedRowsOf({ file: 'a.csv', alert_id: 'ENG-003' })).toEqual([{ file: 'a.csv', line: null, fields: [['alert_id', 'ENG-003']] }])
  })

  it('has none for what is not a cited row, so that the panel shows it as it arrived', () => {
    expect(citedRowsOf(null)).toBeNull()
    expect(citedRowsOf('text')).toBeNull()
    expect(citedRowsOf({ note: 'no file' })).toBeNull()
    expect(citedRowsOf([])).toBeNull()
    expect(citedRowsOf([{ file: 'a.csv' }, 4])).toBeNull()
  })
})
