import type { Limit } from './types'

/** What the value of a limit nobody has set says. */
export const NOT_SET = 'Not set yet. The desk sets it.'

/** What an empty box is told. Anything typed goes to the server, which reads the number from it and says in its own words when it is not one. */
export const EMPTY_BOX = 'Type a number, such as 0.85.'

/** "0.85", "15 minutes": the value exactly as the file holds it, with its unit. Empty for a limit nobody has set. */
export const valueWords = ({ value, unit }: Pick<Limit, 'value' | 'unit'>): string => (value === null ? '' : `${String(value)}${unit ? ` ${unit}` : ''}`)
