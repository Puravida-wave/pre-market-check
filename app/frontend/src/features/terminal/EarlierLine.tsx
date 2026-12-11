import { useState } from 'react'
import { DetailFields } from '../../components/DetailFields'
import { DetailPanel } from '../../components/DetailPanel'
import { RefusedMark } from '../../components/RefusedMark'
import { OpenLine } from './OpenLine'
import { earlierFields } from './terminalFields'
import { lineWords, refusalWords, typedWords } from './terminalWords'
import type { TypedLine } from './types'

/**
 * One line typed before this session, as the desk log keeps it: the line, which opens everything the log says of it in the panel on the right; who typed
 * it, when, and how it ended; and for a line the guard refused, the guard's sentence, or that none was recorded.
 */
export function EarlierLine({ typed }: { typed: TypedLine }) {
  const [open, setOpen] = useState(false)
  return (
    <li className="dx-tm-block" data-refused={!typed.allowed || undefined}>
      <OpenLine line={lineWords(typed)} onOpen={() => setOpen(true)} />
      <p className="dx-tm-info">{typedWords(typed)}</p>
      {!typed.allowed && <p className="dx-tm-said"><RefusedMark /> {refusalWords(typed)}</p>}
      <DetailPanel open={open} title={lineWords(typed)} onClose={() => setOpen(false)}>
        <DetailFields fields={earlierFields(typed)} />
      </DetailPanel>
    </li>
  )
}
