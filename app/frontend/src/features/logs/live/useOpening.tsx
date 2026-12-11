import { useCallback, useState, type ReactNode } from 'react'
import type { LiveLine } from '../../../api/live'
import { usePanels } from '../../../app/layout/panels'
import { OpenedLine } from './OpenedLine'

/** What a line opens, and the panel that shows it. */
export interface Opening {
  /** Whether the line has something behind it: what a process printed, or what the guard or a person did. */
  canOpen: (line: LiveLine) => boolean
  open: (line: LiveLine) => void
  panel: ReactNode
}

/** The line that was opened, and whether its panel is open: the panel stays drawn once opened, so that closing it gives the keyboard back. */
interface Opened {
  line: LiveLine
  open: boolean
}

/**
 * A line of a process's output opens that process, and a line that carries the key of a row of the day's log (the guard's, the stop check's and the
 * desk's, as the server gives it in `ref`) opens the panel of that row. The rest say all they have.
 */
const canOpen = (line: LiveLine): boolean => (line.source === 'output' ? line.process !== null : line.ref !== null)

/** What a press on a line does: a process's output opens the process in the Processes panel, and a line with a key opens the panel of its row. */
export function useOpening(): Opening {
  const { openProcesses } = usePanels()
  const [opened, setOpened] = useState<Opened | null>(null)
  const open = useCallback((line: LiveLine) => {
    if (line.source === 'output') {
      if (line.process !== null) openProcesses(line.process)
      return
    }
    setOpened({ line, open: true })
  }, [openProcesses])
  const panel = opened === null ? null : <OpenedLine line={opened.line} open={opened.open} onClose={() => setOpened({ line: opened.line, open: false })} />
  return { canOpen, open, panel }
}
