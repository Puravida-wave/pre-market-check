import type { RegionMarket } from './types'

export type MarketStatus = RegionMarket['status']

/** A market's status in words, exactly as code set it. The page never changes one and never works one out. */
export const STATUS_WORDS: Record<MarketStatus, string> = {
  not_ready: 'Not ready',
  ready_with_exceptions: 'Ready with exceptions',
  not_due_yet: 'Not due yet',
  closed: 'Closed',
}

/** Is this one of the statuses the page has words for: the board gives its status as text, and the page does not guess at one it does not know. */
export const isMarketStatus = (status: string): status is MarketStatus => Object.hasOwn(STATUS_WORDS, status)

/** A status in words: the page's words for one it knows, and the server's own word, set out as words, for one it does not. */
export const statusWords = (status: string): string => (isMarketStatus(status) ? STATUS_WORDS[status] : status.replace(/_/g, ' '))
