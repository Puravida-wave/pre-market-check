import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { HashReaderSample } from './hashReader.sample'
import { UseAsyncSample } from './useAsync.sample'
import { UseStoreSample } from './useStore.sample'

afterEach(() => {
  cleanup()
  window.location.hash = ''
})

describe('every sample of a shared hook draws, so a person who copies it starts from something that works', () => {
  it('reading says it is reading, then shows the answer, and can read again', async () => {
    render(<UseAsyncSample />)
    expect(screen.getByText('Reading the name.')).toBeTruthy()
    expect(await screen.findByText(/Signed in as Ana Silva\./)).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Read again' }))
    expect(await screen.findByText(/Signed in as Ana Silva\./)).toBeTruthy()
  })

  it('a store is read by slice, and the slice changes when the store does', () => {
    render(<UseStoreSample />)
    expect(screen.getByText(/Market: London/)).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Other market' }))
    expect(screen.getByText(/Market: Tokyo/)).toBeTruthy()
  })

  it('the address of the page names the screen, and the screen follows the address', () => {
    render(<HashReaderSample />)
    expect(screen.getByText('You are on: The first screen')).toBeTruthy()
    act(() => {
      window.location.hash = '#/board'
      window.dispatchEvent(new HashChangeEvent('hashchange'))
    })
    expect(screen.getByText('You are on: The board')).toBeTruthy()
  })
})
