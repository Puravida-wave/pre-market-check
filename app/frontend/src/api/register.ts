import type { ApiError } from '@shared/api/errors'

// Every call of the page ends in an ApiError when it fails, so TanStack Query types `error` so, everywhere.
declare module '@tanstack/react-query' {
  interface Register {
    defaultError: ApiError
  }
}
