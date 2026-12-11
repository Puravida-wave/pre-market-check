import { Button } from '@shared/ui/ui'
import { useWho } from './useWho'

/**
 * Opens the form where a person says who they are and what role they are saved as: the same form the bar's button opens. The button sends nothing of
 * its own. A place that is itself a panel or a dialog says `before`, so that it closes first: nothing opens inside what opened.
 */
export function ChangeWho({ before }: { before?: () => void }) {
  const { sayWho } = useWho()
  return <Button small onClick={() => { before?.(); sayWho() }}>Change who you are</Button>
}
