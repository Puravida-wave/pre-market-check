import { Button } from './ui'

/** Copy this: the one main button of a card, a quiet one beside it, one at work, and one that is off with the reason beside it. */
export function ButtonSample() {
  return (
    <p>
      <Button variant="primary" icon="check">Approve</Button>
      <Button small variant="ghost">Read it again</Button>
      <Button busy>Saving</Button>
      <Button unavailable why="Only the Execution trader may decide hold or trade.">Hold</Button>
    </p>
  )
}
