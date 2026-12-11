import { queryOptions, useQuery } from '@tanstack/react-query'
import { useDay } from '../lib/day'
import type { Api } from './api'
import { useApi } from './context'
import { deskKey } from './keys'
import type { Schema } from './types'

/** GET /meta as a whole: the mode, the days, who is at the desk and in which roles, the job card and the limits the desk owns. */
export type Meta = Schema<'Meta'>
export type DayInfo = Schema<'Day'>
export type Person = Schema<'Person'>
export type Role = Schema<'Role'>

/**
 * GET /meta: what every screen stands on. The bar says the mode, the date and who is at the page from it, a form that needs a saved person finds
 * them in it, and Settings lists its days, people and roles. A part of it that could not be read is null, with its sentence in `problems`.
 */
export function metaQuery(api: Api) {
  return queryOptions({
    queryKey: deskKey('meta'),
    queryFn: ({ signal }) => api.get('/api/meta', { signal }),
  })
}

/** What the desk says of itself. */
export function useMeta() {
  return useQuery(metaQuery(useApi()))
}

/** Whether the desk is the sandbox's copy. False until the desk has said, so a tool that only the sandbox has is not offered on a guess. */
export function useIsSandbox(): boolean {
  return useMeta().data?.mode === 'sandbox'
}

/**
 * The day that is open, by name: the one the address names, else the day the desk opened on. Undefined while the desk has not been read and the
 * address names none.
 */
export function useOpenDay(): string | undefined {
  const named = useDay()
  const meta = useMeta()
  return named ?? meta.data?.day
}
