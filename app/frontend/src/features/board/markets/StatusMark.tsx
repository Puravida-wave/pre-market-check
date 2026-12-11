import { Icon, type IconName } from '@shared/ui/Icon'
import { isMarketStatus, statusWords, type MarketStatus } from '../marketWords'
import '../../../components/words.css'

/** The shape of each status, drawn beside its words: a person who cannot tell the colours apart still reads which one it is. */
const SHAPE: Record<MarketStatus, IconName> = {
  not_ready: 'octagon',
  ready_with_exceptions: 'alert',
  not_due_yet: 'clock',
  closed: 'slash',
}

/** A market's status as the board has it: its words, a shape and a colour. The words are code's; the shape and the colour only back them up. */
export function StatusMark({ status }: { status: string }) {
  if (!isMarketStatus(status)) return <span className="dx-badge">{statusWords(status)}</span>
  return (
    <span className="dx-badge" data-status={status}>
      <Icon name={SHAPE[status]} size={14} />
      {statusWords(status)}
    </span>
  )
}
