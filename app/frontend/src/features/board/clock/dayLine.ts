/**
 * The line of the day the clock is drawn on: one day long from the server's first open, in minutes. Every place on it is the server's own (its
 * minutes from the first open): the page draws there and works out none. A browser draws an SVG in single-precision numbers, so the line is in
 * minutes from its start and never in milliseconds since 1970, which it would place nowhere.
 */
export const DAY_MINUTES = 1_440

/**
 * The strip of hour labels over the clock's lanes, on the same line of the day: its height, and the size and line of its labels, in minutes, so the
 * strip keeps its shape and its letters are never stretched. A thirty-second of a day tall.
 */
export const HOUR_STRIP = { height: 45, size: 22.5, line: 31.7 } as const
