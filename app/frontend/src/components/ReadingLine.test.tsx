import { ApiError } from '@shared/api/errors'
import { QueryClientProvider, useQuery, type QueryClient } from '@tanstack/react-query'
import { act, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it } from 'vitest'
import { createQueryClient } from '../app/queryClient'
import { ReadingLine } from './ReadingLine'

let client: QueryClient
let reading: () => Promise<string>

function Part() {
  const query = useQuery({ queryKey: ['part'], queryFn: () => reading() })
  return <ReadingLine query={query} what="the history" />
}

const drawn = () => render(<QueryClientProvider client={client}><Part /></QueryClientProvider>)

describe("the line that stands in a part's place while it is read, and says why it could not be", () => {
  beforeEach(() => {
    client = createQueryClient()
  })

  it('says that the part is being read, and says nothing once it is read', async () => {
    let answer: (text: string) => void = () => undefined
    reading = () => new Promise((resolve) => { answer = resolve })
    drawn()
    expect(screen.getByText('Reading the history.')).toBeTruthy()
    await act(async () => answer('read'))
    await waitFor(() => expect(screen.queryByText(/history/)).toBeNull())
  })

  it("says that it could not be read, in the server's own sentence, when the first reading failed", async () => {
    reading = () => Promise.reject(new ApiError(404, 'not_found', 'The history is not built yet.'))
    drawn()
    expect(await screen.findByText('The history could not be read: The history is not built yet.')).toBeTruthy()
  })

  it('says that what is on screen is from the last reading when a later reading fails', async () => {
    reading = () => Promise.resolve('read')
    drawn()
    await waitFor(() => expect(screen.queryByText('Reading the history.')).toBeNull())
    reading = () => Promise.reject(new ApiError(409, 'unreadable', 'The history is locked.'))
    await act(async () => client.refetchQueries())
    expect(await screen.findByText('The history could not be read: The history is locked. What you see is from the last reading.')).toBeTruthy()
  })
})
