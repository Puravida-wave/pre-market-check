import { useState } from 'react'
import type { HandoverResult } from '../../../shared/api/types'
import { Disclosure } from '../../../shared/ui/ui'
import { scrubPaths } from '../../../shared/lib/paths'

/** The handover note exactly as the server wrote it: what the job is, who owns it, and what Engineering has to add for each step. */
export function HandoverNote({ handover }: { handover: HandoverResult }) {
  const [open, setOpen] = useState(true)
  return (
    <Disclosure title="The handover note, as written" open={open} onToggle={setOpen}>
      <p className="hood-caption">Written to <span className="mono">{handover.path}</span>.</p>
      <pre className="changes">{scrubPaths(handover.text)}</pre>
    </Disclosure>
  )
}
