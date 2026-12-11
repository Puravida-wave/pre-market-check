import { usePanels } from '../../app/layout/panels'
import { TerminalDock } from './TerminalDock'
import { useSession } from './useSession'
import { useTerminal } from './queries'

/**
 * What lives as long as the Terminal is open or hidden: what it may run (read once), and the lines of the session. Both stay here while the Terminal is
 * hidden, so that opening it again reads nothing and loses nothing; closing it unmounts this, and the session ends.
 */
export function TerminalSession({ open }: { open: boolean }) {
  const { setTerminal } = usePanels()
  const terminal = useTerminal()
  const session = useSession()
  if (!open) return null
  return <TerminalDock terminal={terminal} session={session} onHide={() => setTerminal('hidden')} onClose={() => setTerminal('closed')} />
}
