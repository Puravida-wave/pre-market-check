import { describe, expect, it } from 'vitest'
import { endpointOf, shapeOf } from './test/keys'

describe('the row of the key table an answer belongs to', () => {
  it('is the method and the address without its query', () => {
    expect(endpointOf('GET', '/api/morning?day=practice')).toBe('GET /api/morning')
    expect(endpointOf('POST', '/api/notes')).toBe('POST /api/notes')
  })

  it('is the one row of a file, whatever the day and the file', () => {
    expect(endpointOf('GET', '/api/days/practice/file?path=context/handover.md')).toBe('GET /api/days/{day}/file')
  })

  it('follows a row that points at another row', () => {
    expect(shapeOf('POST /api/board/decision')).toBe(shapeOf('GET /api/board'))
  })

  it('says so when the table has no such row', () => {
    expect(() => shapeOf('GET /api/nothing')).toThrow('keys.json has no row for GET /api/nothing.')
  })
})
