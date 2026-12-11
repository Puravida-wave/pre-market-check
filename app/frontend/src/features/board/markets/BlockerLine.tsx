import { EmptyOr } from '../../../components/EmptyOr'
import { SourceButton } from '../../file/SourceButton'
import { ResultNote } from '../checks/ResultNote'
import type { BoardBlocker } from '../types'

interface BlockerLineProps {
  blocker: BoardBlocker
  day: string
  /** Runs just before a file opens: the panel closes first, for nothing opens inside what opened. */
  beforeFile: () => void
}

/**
 * One blocker of a market, as the board gives it: whether it stops the market or only needs a look, what it says, its owner and next step, the row of a
 * file it rests on, and what the agents said of it with what code checked of that. Nothing is joined here: all of it is the blocker's own.
 */
export function BlockerLine({ blocker, day, beforeFile }: BlockerLineProps) {
  return (
    <>
      <p><b>{blocker.blocks ? 'Stops it' : 'Needs a look'}</b> {blocker.text}</p>
      <p className="dx-meta">Owner <b><EmptyOr text={blocker.owner} word="not set" /></b>{blocker.next_step ? ` · Next: ${blocker.next_step}` : ''}</p>
      <p className="dx-meta">Row <SourceButton day={day} file={blocker.file} line={blocker.line} before={beforeFile} /></p>
      <ResultNote blocker={blocker} />
    </>
  )
}
