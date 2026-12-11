import { usePanels } from '../../app/layout/panels'
import { TerminalSession } from './TerminalSession'

/**
 * The Terminal at the foot of any screen. It stands once, in the page's frame, and is there while the page's panels say it is open or hidden: closed, it
 * is not drawn at all and its session is gone; hidden, it is not drawn either, but its lines are kept for when it is opened again.
 */
export function TerminalPanel() {
  const { terminal } = usePanels()
  return terminal === 'closed' ? null : <TerminalSession open={terminal === 'open'} />
}
