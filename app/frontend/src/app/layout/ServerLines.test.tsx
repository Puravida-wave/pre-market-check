import { act, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { LostServer } from './LostServer'
import { Refused } from './Refused'
import { ServerBack } from './ServerBack'

describe('the line for a lost server', () => {
  it('says when, and that what is shown is from then, as an alert', () => {
    render(<LostServer lostAt={Date.UTC(2026, 11, 10, 8, 5, 9)} />)
    expect(screen.getByRole('alert').textContent).toBe('This page lost the server at 08:05:09. What you see is from then.')
  })
})

describe('the line for a refusal', () => {
  it('gives the server\'s sentence whole, after one lead-in of the page\'s own', () => {
    render(<Refused sentence="No such day." />)
    expect(screen.getByRole('alert').textContent).toBe('The server refused to answer: No such day.')
  })
})

describe('the line for a server that is back', () => {
  beforeEach(() => vi.useFakeTimers())
  afterEach(() => vi.useRealTimers())

  it('is on the page from the start and empty, so that the words that come into it are read out', () => {
    render(<ServerBack backAt={null} />)
    expect(screen.getByRole('status').textContent).toBe('')
  })

  it('says it for ten seconds, and then takes the words away', () => {
    const { rerender } = render(<ServerBack backAt={null} />)
    rerender(<ServerBack backAt={Date.UTC(2026, 11, 10, 8, 5, 9)} />)
    expect(screen.getByRole('status').textContent).toBe('The server is back at 08:05:09. What you see was read again.')
    act(() => vi.advanceTimersByTime(9_999))
    expect(screen.getByRole('status').textContent).not.toBe('')
    act(() => vi.advanceTimersByTime(1))
    expect(screen.getByRole('status').textContent).toBe('')
  })
})
