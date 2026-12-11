import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { NOT_RECORDED, NotRecorded } from './NotRecorded'
import { RefusedMark } from './RefusedMark'
import { Said } from './Said'
import { WhoMark } from './WhoMark'

describe('the small words every screen says alike', () => {
  it('says "not recorded" for what the server did not record, in words, never a blank or a 0', () => {
    expect(NOT_RECORDED).toBe('not recorded')
    render(<NotRecorded />)
    expect(screen.getByText('not recorded')).toBeTruthy()
  })

  it('says the words the server gave, and that they were not recorded when it gave none', () => {
    const { rerender } = render(<Said words="07:45:02" />)
    expect(screen.getByText('07:45:02')).toBeTruthy()
    rerender(<Said words={null} />)
    expect(screen.getByText('not recorded')).toBeTruthy()
    rerender(<Said words="" />)
    expect(screen.getByText('not recorded')).toBeTruthy()
  })

  it('marks a refused call in words, in strong type, so that a table never marks it by its look alone', () => {
    render(<RefusedMark />)
    expect(screen.getByText('Refused.').tagName).toBe('STRONG')
  })

  it('marks who did something as one word: Code, AI or Person, with its shape on the element', () => {
    render(<><WhoMark who="code" /><WhoMark who="agent" /><WhoMark who="person" /></>)
    expect(screen.getByText('Code').getAttribute('data-who')).toBe('code')
    expect(screen.getByText('AI').getAttribute('data-who')).toBe('agent')
    expect(screen.getByText('Person').getAttribute('data-who')).toBe('person')
  })

  it('marks a step by its number in the shape of who does it, and reads the word out after the number', () => {
    render(<WhoMark who="person" n={13} />)
    const mark = screen.getByText('13', { exact: false })
    expect(mark.getAttribute('data-who')).toBe('person')
    expect(mark.textContent).toBe('13 Person')
  })
})
