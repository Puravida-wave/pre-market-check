import { useQuery } from '@tanstack/react-query'
import { useDay } from '../lib/day'
import { useApi } from './context'
import { isServerLost } from './errors'
import { versionQuery } from './version'

/**
 * Whether the page has lost the server: the page's own watch of the version, which the page frame runs, last failed because nothing answered. It reads
 * the watch's query and starts no poll of its own. A decision is off while it is true, because what is on screen may be old.
 */
export function useServerLost(): boolean {
  return isServerLost(useQuery(versionQuery(useApi(), useDay())).error)
}
