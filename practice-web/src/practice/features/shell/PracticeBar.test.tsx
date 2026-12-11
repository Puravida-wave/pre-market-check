import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { StartPlace } from '../../../shared/api/start'
import { PracticeBar } from './PracticeBar'

afterEach(cleanup)

const PLACES: StartPlace[] = [
  { id: 'practice', title: 'Practice', sentence: 'Learn the eight chapters.', url: 'http://127.0.0.1:8765/', mode: null },
  { id: 'app', title: 'App', sentence: 'The desk works here.', url: 'http://127.0.0.1:8800/#/markets', mode: 'sandbox' },
]

const bar = (places?: StartPlace[] | null) => render(
  <PracticeBar route={{ view: 'today' }} places={places} subtitle="Practice morning" status="No schedule yet" clock="" waiting={null} onFiles={vi.fn()} onControls={vi.fn()} />,
)

describe('the bar of the practice app has one link back to the start page, when there is something to choose', () => {
  it('goes to the start page of the App when two places run, from the same shared link as the App\'s own bar', () => {
    bar(PLACES)
    expect(screen.getByRole('link', { name: 'Start' }).getAttribute('href')).toBe('http://127.0.0.1:8800/')
  })

  it('has no link while the places are not known, and none when only one place runs', () => {
    bar(null)
    expect(screen.queryByRole('link', { name: 'Start' })).toBeNull()
    cleanup()
    bar(PLACES.slice(0, 1))
    expect(screen.queryByRole('link', { name: 'Start' })).toBeNull()
  })

  it('has no link when the places are not given at all, as the practice app stood before the start page', () => {
    bar()
    expect(screen.queryByRole('link')).toBeNull()
  })
})
