// The one place where the page counts one step: a counter that goes up, and the number of a row from its place.
// None of it is a figure of the desk's. The rest of the page works out nothing.

/** The number after `n`: a counter that goes up by one. */
export const next = (n: number): number => n + 1

/** The number of the row at `place`: places start at 0, and the first line of a file is line 1. */
export const numberOfRow = (place: number): number => place + 1
