import { useState } from 'react'
import { useChange } from '../../api/change'
import { isRefusal } from '../../api/errors'
import { useDay } from '../../lib/day'
import { useWho } from '../who/useWho'
import type { LineRan, TerminalBody } from './types'

/** How a line of this session came out: it ran, the guard or the server refused it in a sentence, or the server could not be reached. */
export type Outcome = { how: 'ran'; ran: LineRan } | { how: 'refused'; sentence: string } | { how: 'lost'; sentence: string }

/** One line typed in this panel, with how it came out. */
export type Entry = Outcome & { key: number; line: string }

/** What the Terminal keeps of this session. */
export interface Session {
  /** The lines of the session, oldest first. */
  entries: Entry[]
  /** The line that is running now, or null: the input waits until it is done. */
  running: string | null
  run: (line: string) => void
}

/**
 * The lines run in the Terminal while it is open or hidden, oldest first. Each line is sent once, as the saved person who is at the page, for the day the
 * address names, and shown as the server answered it: a refusal is its own sentence, word for word. One line runs at a time. The page sets no time limit of
 * its own for a line: the server stops it after its own limit, and a limit guessed here could say "no answer" while the line still runs. A line that runs is
 * also a process, in the Processes panel.
 */
export function useSession(): Session {
  const day = useDay()
  const { name } = useWho()
  const [entries, setEntries] = useState<Entry[]>([])
  const send = useChange((api, body: TerminalBody) => api.post('/api/terminal', { body, timeoutMs: null }))
  const run = (line: string) => {
    const finish = (outcome: Outcome) => setEntries((now) => [...now, { key: now.length, line, ...outcome }])
    send.mutate({ day, line, by: name }, {
      onSuccess: (ran) => finish({ how: 'ran', ran }),
      onError: (error) => finish({ how: isRefusal(error) ? 'refused' : 'lost', sentence: error.message }),
    })
  }
  return { entries, running: send.isPending ? send.variables.line : null, run }
}
