import { createContext, useContext, useMemo, useState, type ReactNode } from 'react'

/** The Terminal is closed, open, or hidden with the lines of its session kept. */
export type TerminalShown = 'closed' | 'open' | 'hidden'

/** What the Processes panel shows: the list of them, or one of them by its id. */
export interface ProcessesShown {
  id: string | null
}

/** The three panels the page can open over any screen: the steps of the run and the processes, from the right, and the Terminal, at the foot. */
export interface Panels {
  /** The steps of the run are open. */
  steps: boolean
  openSteps: () => void
  closeSteps: () => void
  /** The processes are open, and which one is shown; null while the panel is closed. */
  processes: ProcessesShown | null
  /** Opens the processes: the list, or one of them when an id is given. Called again with none it goes back to the list. */
  openProcesses: (id?: string) => void
  closeProcesses: () => void
  terminal: TerminalShown
  setTerminal: (shown: TerminalShown) => void
}

const PanelsContext = createContext<Panels | null>(null)

/**
 * Holds which of the panels is open. The strip's three buttons and a tool's block that points at its process say it; the
 * panels themselves read it and close themselves through it. It stands in the page's frame, once.
 */
export function PanelsProvider({ children }: { children: ReactNode }) {
  const [steps, setSteps] = useState(false)
  const [processes, setProcesses] = useState<ProcessesShown | null>(null)
  const [terminal, setTerminal] = useState<TerminalShown>('closed')
  const panels = useMemo<Panels>(
    () => ({
      steps,
      openSteps: () => setSteps(true),
      closeSteps: () => setSteps(false),
      processes,
      openProcesses: (id) => setProcesses({ id: id ?? null }),
      closeProcesses: () => setProcesses(null),
      terminal,
      setTerminal,
    }),
    [steps, processes, terminal],
  )
  return <PanelsContext value={panels}>{children}</PanelsContext>
}

/** Which panels are open, and the ways to open and close them. */
export function usePanels(): Panels {
  const panels = useContext(PanelsContext)
  if (panels === null) throw new Error('usePanels was called outside a PanelsProvider: the page frame provides it.')
  return panels
}
