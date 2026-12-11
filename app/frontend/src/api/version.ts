import { queryOptions } from '@tanstack/react-query'
import type { Api } from './api'
import { keys } from './keys'
import { WATCH_MS } from './polling'

/** The page asks every 3 seconds, so an answer that takes longer than 2.5 is as good as no answer. */
const VERSION_TIMEOUT_MS = 2500

/**
 * GET /version: a short text that changes when anything the screens show for the day changes. Without a day it is the day the desk opened on. The one
 * read the page repeats for as long as it is open: every 3 seconds, one at a time, none while the tab is hidden. A poll that fails is not tried again,
 * because the next poll is the retry.
 */
export function versionQuery(api: Api, day: string | undefined) {
  return queryOptions({
    queryKey: keys.version(day),
    queryFn: async ({ signal }) => (await api.get('/api/version', { query: { day }, signal, timeoutMs: VERSION_TIMEOUT_MS })).version,
    refetchInterval: WATCH_MS,
    retry: false,
    staleTime: 0,
  })
}
