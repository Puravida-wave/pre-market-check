import type { Room } from '../app/screens'
import type { NextPage } from './simple.pages'
import type { Reading } from './simple.reading'

/** One screen at one moment of the recorded morning: as it opens, and then with each "Next 25" pressed. */
export interface Seen {
  moment: string
  screen: string
  /** The row of tabs the screen is in: the bar shows that row. */
  room: Room
  opened: Reading
  pages: NextPage[]
  /** The morning has drafts to decide: the server's own list of what waits names at least one, as recorded. */
  draftsWait: boolean
  /** What the server said, word for word, when it refused the answer this screen opens on: from the recording, never from the page. Null if it did not. */
  refused: string | null
}
