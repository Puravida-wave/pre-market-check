import { render } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { StatusMark } from './StatusMark'

const STATUSES = ['not_ready', 'ready_with_exceptions', 'not_due_yet', 'closed']

/** The markup of a shape, as the page draws it, or null for none. */
const serialised = (shape: Element | null): string | null => (shape === null ? null : new XMLSerializer().serializeToString(shape))

/** The mark of a status as drawn: its words, and the markup of its shape. */
function drawn(status: string) {
  const { container, unmount } = render(<StatusMark status={status} />)
  const mark = {
    words: container.textContent,
    shape: serialised(container.querySelector('svg')),
    status: container.firstElementChild?.getAttribute('data-status') ?? null,
  }
  unmount()
  return mark
}

describe('a market\'s status, as a word and a shape', () => {
  it('says each status in the words code gave it, with the status on the element for the colour to follow', () => {
    expect(STATUSES.map((status) => drawn(status))).toMatchObject([
      { words: 'Not ready', status: 'not_ready' },
      { words: 'Ready with exceptions', status: 'ready_with_exceptions' },
      { words: 'Not due yet', status: 'not_due_yet' },
      { words: 'Closed', status: 'closed' },
    ])
  })

  it('draws a shape for each status, and no two statuses share one, so that the colour is never the only signal', () => {
    const shapes = STATUSES.map((status) => drawn(status).shape)
    expect(shapes.every((shape) => shape !== null && shape !== '')).toBe(true)
    expect(new Set(shapes).size).toBe(STATUSES.length)
  })

  it('hides the shape from a screen reader, which hears the words', () => {
    const { container } = render(<StatusMark status="not_ready" />)
    expect(container.querySelector('svg')?.getAttribute('aria-hidden')).toBe('true')
  })

  it('says a status the page has no words for as the server gave it, with no shape and no colour of its own', () => {
    expect(drawn('on_hold')).toEqual({ words: 'on hold', shape: null, status: null })
  })
})
