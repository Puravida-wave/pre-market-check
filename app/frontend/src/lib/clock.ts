/**
 * The page's own clock as HH:MM:SS UTC, for what happened to the page itself: it lost the server, or read something, at this time. Never the
 * computer's time zone.
 */
export const clockOf = (moment: number): string => new Date(moment).toISOString().slice(11, 19)
