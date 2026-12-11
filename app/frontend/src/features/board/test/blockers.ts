// What a blocker is, as the board and the checks table give it: the same record in both. A test changes a part with a patch.
import type { BoardBlocker } from '../types'

export const aBlocker = (blocker: Partial<BoardBlocker> = {}): BoardBlocker => ({
  item: '5:XLON_MD_Primary',
  text: 'Critical alert (Feed), not acknowledged, raised 2026-11-04T07:42:18Z',
  file: 'alerts_check.csv',
  line: 2,
  owner: 'Platform Support',
  next_step: 'Platform Support looks into it and checks again in 15 minutes.',
  agent_note: null,
  note_checked: false,
  note_held: null,
  looked_into: false,
  blocks: true,
  ...blocker,
})

/** The Critical engine alert that stands on New York until it opens: the blocker of the US cell and of New York on the board. */
export const newYorkBlocker = (): BoardBlocker => aBlocker({
  item: '5:ENG-003',
  text: 'Critical alert (Engine), not acknowledged, raised 2026-11-04T07:28:11Z',
  line: 6,
  owner: 'ATI',
  next_step: 'XNAS opens at 14:30Z and its connections are due from 13:30Z. Check again before it opens.',
})
