import { useMutation, useQueryClient } from '@tanstack/react-query'
import type { Api } from './api'
import { useApi } from './context'
import { keys } from './keys'

/**
 * A change a person asks for (a POST or a PUT): `send` makes the one call with the page's client, and the hook answers with what a button needs, as
 * TanStack Query's mutation does (`mutate`, `isPending`, `data`, `error`). The page never sends a change twice by itself: a person presses again.
 * When it worked, everything the screens read is marked out of date, so that what it changed is on screen at once and the page does not wait for the
 * next poll of the version. A refusal is an `ApiError` whose message is the server's own sentence; nothing is marked out of date for it.
 */
export function useChange<Variables, Answer>(send: (api: Api, variables: Variables) => Promise<Answer>) {
  const api = useApi()
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (variables: Variables) => send(api, variables),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: keys.desk })
    },
  })
}
