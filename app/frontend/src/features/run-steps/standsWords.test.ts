import { describe, expect, it } from 'vitest'
import { STATUS_WORD } from '../../lib/stepWords'
import { STANDS } from './standsWords'

describe('where a step stands, in the words of the Run steps panel', () => {
  it('is the desk\'s word for every status but one', () => {
    expect({ ...STANDS, waiting: STATUS_WORD.waiting }).toEqual(STATUS_WORD)
  })

  it('says only "Waiting" for a step that waits: what it waits for is the server\'s own words after the dot', () => {
    expect(STANDS.waiting).toBe('Waiting')
  })
})
