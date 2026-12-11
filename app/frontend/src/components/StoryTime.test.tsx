import { render } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { StoryTime } from './StoryTime'

const said = (story: string | null | undefined, at: string | null | undefined): string => {
  const { container } = render(<p><StoryTime story={story} at={at} /></p>)
  return container.textContent ?? ''
}

describe('every time of a record is said one way: the real time, then the story\'s time said as the story\'s', () => {
  it('leads with the real time, and says the time of the story after it, as the story\'s', () => {
    expect(said('07:46', '2026-12-03T16:19:47Z')).toBe("2026-12-03 16:19:47Z (07:46 on the story's clock)")
  })

  it('says only the real time when the record holds no time of the story', () => {
    expect(said(undefined, '2026-12-03T16:19:47Z')).toBe('2026-12-03 16:19:47Z')
    expect(said('', '2026-12-03T16:19:47Z')).toBe('2026-12-03 16:19:47Z')
  })

  it('says the time of the story as the story\'s when the record holds no real time, and does not call it the time', () => {
    expect(said('07:46', null)).toBe("07:46 on the story's clock")
  })

  it('says that no time is recorded when the record holds neither', () => {
    expect(said(undefined, undefined)).toBe('time not recorded')
    expect(said(null, '')).toBe('time not recorded')
  })

  it('marks the real time as a machine time, so that a reader of the page can take it as one', () => {
    const { container } = render(<p><StoryTime story="07:46" at="2026-12-03T16:19:47Z" /></p>)
    expect(container.querySelector('time[datetime="2026-12-03T16:19:47Z"]')?.textContent).toBe('2026-12-03 16:19:47Z')
  })
})
