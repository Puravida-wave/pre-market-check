import { queryOptions, useQuery } from '@tanstack/react-query'
import type { Api } from '../../api/api'
import { useApi } from '../../api/context'

/**
 * GET /terminal: what the Terminal may run, and the lines typed before. It is read when the Terminal is opened and not again while it stays open: the
 * lines of the session are shown as they ran, and a second reading would show each of them twice. So the key is not under the desk's (the watch of the
 * server's version marks only those out of date), and a closed Terminal keeps nothing (`gcTime` 0): opening it again reads it afresh.
 */
export function terminalQuery(api: Api) {
  return queryOptions({
    queryKey: ['terminal'] as const,
    queryFn: ({ signal }) => api.get('/api/terminal', { signal }),
    gcTime: 0,
  })
}

/** What the Terminal may run and what was typed before, read once while the Terminal is open. */
export const useTerminal = () => useQuery(terminalQuery(useApi()))
