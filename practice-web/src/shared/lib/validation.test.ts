import { describe, expect, it } from 'vitest'
import { validateApprover } from './validation'

describe('the name of a person who decides', () => {
  it('needs a real name', () => {
    expect(validateApprover('')).toMatch(/type your name/i)
    expect(validateApprover('   ')).toMatch(/type your name/i)
    expect(validateApprover('A')).toMatch(/full name/i)
    expect(validateApprover('x'.repeat(81))).toMatch(/too long/i)
  })

  it('accepts a name', () => {
    expect(validateApprover('Ana Ruiz')).toBeNull()
    expect(validateApprover('  Ana Ruiz  ')).toBeNull()
  })
})
