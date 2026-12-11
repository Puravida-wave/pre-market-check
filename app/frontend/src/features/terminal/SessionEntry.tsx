import { useState } from 'react'
import { DetailFields } from '../../components/DetailFields'
import { DetailPanel } from '../../components/DetailPanel'
import { RefusedMark } from '../../components/RefusedMark'
import { OpenLine } from './OpenLine'
import { sessionFields } from './terminalFields'
import { endedWords } from './terminalWords'
import type { Entry } from './useSession'

/**
 * One line of this session: the prompt and what was typed, which opens how it came out in the panel on the right, then what it printed, or the server's
 * sentence for why it did not run, word for word. What the output does not say is said in a quiet line: that it is cut, how the line ended and what a
 * question cost. A line the server could not be reached for says that it is not known whether it ran, and never that it was refused.
 */
export function SessionEntry({ entry }: { entry: Entry }) {
  const [open, setOpen] = useState(false)
  return (
    <li className="dx-tm-block" data-refused={entry.how === 'refused' || undefined}>
      <OpenLine line={entry.line} onOpen={() => setOpen(true)} />
      {entry.how === 'ran' && (
        <>
          {entry.ran.truncated && <p className="dx-tm-info">The command printed more than this: what follows is its end.</p>}
          {entry.ran.output === '' ? <p className="dx-tm-info">It printed nothing.</p> : <pre className="dx-tm-said">{entry.ran.output}</pre>}
          <p className="dx-tm-info">{endedWords(entry.ran)}</p>
          {typeof entry.ran.cost_usd === 'string' && <p className="dx-tm-info">Cost {entry.ran.cost_usd}, as Claude Code estimates it.</p>}
        </>
      )}
      {entry.how === 'refused' && <p className="dx-tm-said"><RefusedMark /> {entry.sentence}</p>}
      {entry.how === 'lost' && (
        <>
          <p className="dx-tm-warn">{entry.sentence}</p>
          <p className="dx-tm-info">Whether the line ran is not known.</p>
        </>
      )}
      <DetailPanel open={open} title={entry.line} onClose={() => setOpen(false)}>
        <DetailFields fields={sessionFields(entry)} />
      </DetailPanel>
    </li>
  )
}
