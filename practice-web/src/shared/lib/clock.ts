import type { Market } from '../api/types'

interface MarketOpen {
  city: string
  at: string
}

/** The cities the practice morning's headline markets are called. */
export const CITY_OF_MIC: Record<string, string> = { XLON: 'London', XNAS: 'New York', XTKS: 'Tokyo' }

export const minutesOf = (hhmm: string): number => Number(hhmm.slice(0, 2)) * 60 + Number(hhmm.slice(3, 5))

/** A clock `minutes` later: "07:55" for "07:45" and 10. */
export const plusMinutes = (clock: string, minutes: number): string => {
  const total = (minutesOf(clock) + minutes) % (24 * 60)
  return `${String(Math.floor(total / 60)).padStart(2, '0')}:${String(total % 60).padStart(2, '0')}`
}

/** "08:00" from a UTC time such as 2026-11-04T08:00:00Z. Empty when it is not a time. */
export const hhmm = (iso: string | null | undefined): string => (iso && /T(\d\d:\d\d)/.exec(iso)?.[1]) || ''

/** The markets the clock pill counts down to. */
const PILL_MARKETS = ['XLON', 'XNAS']

/** The London and New York opens the run read, earliest first. Nothing before a run has read them: the countdown waits for the checks. */
export function opensOf(markets: Market[]): MarketOpen[] {
  const found = PILL_MARKETS.flatMap((mic) => {
    const at = hhmm(markets.find((m) => m.mic === mic)?.open_utc)
    return at ? [{ city: CITY_OF_MIC[mic]!, at }] : []
  })
  return found.sort((a, b) => minutesOf(a.at) - minutesOf(b.at))
}

/** Within this many minutes of an open the pill counts down. Further off, it says the time. */
const COUNTDOWN_MINUTES = 90
/** A market that opened this recently is "open". */
const JUST_OPENED_MINUTES = 15

/** What the clock pill says after the time: "London opens in 15 min", "London is open", "New York opens in 15 min". */
export function clockLabel(clock: string, opens: MarketOpen[]): string {
  const now = minutesOf(clock)
  const justOpened = opens.find((o) => now - minutesOf(o.at) >= 0 && now - minutesOf(o.at) < JUST_OPENED_MINUTES)
  if (justOpened) return `${justOpened.city} is open`
  const next = opens.find((o) => minutesOf(o.at) > now)
  if (!next) return ''
  const wait = minutesOf(next.at) - now
  return wait <= COUNTDOWN_MINUTES ? `${next.city} opens in ${wait} min` : `${next.city} opens at ${next.at}`
}
