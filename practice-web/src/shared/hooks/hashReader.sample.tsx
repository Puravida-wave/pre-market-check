import { hashReader } from './hashReader'

/** The screen a page's address names: `#/board` is the board, anything else is the first screen. */
const screenOf = (hash: string): string => (hash === '#/board' ? 'The board' : 'The first screen')

const useScreenName = hashReader(screenOf)

/** Copy this: a hook that follows the address of the page. Make it once, at the top of a file, from the function that reads an address. */
export function HashReaderSample() {
  const screen = useScreenName()
  return <p>You are on: {screen}</p>
}
