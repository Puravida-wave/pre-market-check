import { ApiError, CODE } from '@shared/api/errors'
import { QueryClientProvider, onlineManager, useMutation, useQuery, type QueryClient } from '@tanstack/react-query'
import { act, render } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { tick } from '../test/time'
import { createQueryClient } from './queryClient'

let client: QueryClient

beforeEach(() => {
  vi.useFakeTimers()
  client = createQueryClient()
})
afterEach(() => {
  client.clear()
  onlineManager.setOnline(true)
  vi.useRealTimers()
})

describe('the defaults of the page', () => {
  it('keep what was read as current until the server says otherwise, and read nothing again for a window that comes into focus', () => {
    const queries = client.getDefaultOptions().queries
    expect(queries?.staleTime).toBe(Infinity)
    expect(queries?.refetchOnWindowFocus).toBe(false)
  })
})

describe('a read that fails', () => {
  const failing = (error: ApiError) => {
    const read = vi.fn(() => Promise.reject(error))
    function Read() {
      useQuery({ queryKey: ['x'], queryFn: read })
      return null
    }
    render(<QueryClientProvider client={client}><Read /></QueryClientProvider>)
    return read
  }

  it('is not asked again when the server said no: the sentence would be the same', async () => {
    const read = failing(new ApiError(409, 'no_run', 'The checks have not run for this day.'))
    await tick(60_000)
    expect(read).toHaveBeenCalledTimes(1)
  })

  it('is asked once more when the server could not be reached, and then given up', async () => {
    const read = failing(new ApiError(0, CODE.network, 'The app could not reach the server.'))
    await tick(60_000)
    expect(read).toHaveBeenCalledTimes(2)
  })

  it('still reaches the server when the browser says it is offline, because the server is on this computer', async () => {
    onlineManager.setOnline(false)
    const read = vi.fn(() => Promise.resolve('answer'))
    function Read() {
      useQuery({ queryKey: ['y'], queryFn: read })
      return null
    }
    render(<QueryClientProvider client={client}><Read /></QueryClientProvider>)
    await tick(0)
    expect(read).toHaveBeenCalledTimes(1)
  })
})

describe('a change that fails', () => {
  it('is never sent twice, whatever failed: a decision is recorded once', async () => {
    const send = vi.fn(() => Promise.reject(new ApiError(0, CODE.network, 'The app could not reach the server.')))
    function Send() {
      const change = useMutation({ mutationFn: send })
      return <button type="button" onClick={() => change.mutate()}>send</button>
    }
    const page = render(<QueryClientProvider client={client}><Send /></QueryClientProvider>)
    await act(async () => page.getByRole('button').click())
    await tick(60_000)
    expect(send).toHaveBeenCalledTimes(1)
  })
})
