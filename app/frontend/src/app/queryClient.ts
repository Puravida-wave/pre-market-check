import { QueryClient } from '@tanstack/react-query'
import { shouldRetry } from '../api/errors'
import '../api/register'

/**
 * The one QueryClient of the page, with the defaults of a desk:
 *
 * - What was read is current until the server says its version moved (`staleTime` never runs out), and the watch then marks it out of date. Nothing is
 *   read again for a tab coming into focus: a desk that switches windows all morning must not read everything each time.
 * - The server is on this computer, so `networkMode` is `always`: a laptop with its Wi-Fi off still reaches 127.0.0.1, and a read must not wait for a
 *   network that the page does not use.
 * - A read that failed is tried once more unless the server said no. A change is never sent twice: a decision is recorded once.
 */
export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: { networkMode: 'always', staleTime: Infinity, refetchOnWindowFocus: false, retry: shouldRetry },
      mutations: { networkMode: 'always', retry: false },
    },
  })
}
