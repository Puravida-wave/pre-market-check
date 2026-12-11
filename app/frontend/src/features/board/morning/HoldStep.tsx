import { DECIDE_HOLD_OR_TRADE } from '@shared/lib/permissions'
import { Unread } from '../../../components/Unread'
import { useRoleLine } from '../../../components/useRoleLine'
import { ChangeWho } from '../../who/ChangeWho'
import type { Board, BoardMarket } from '../types'
import { DueMarkets } from './DueMarkets'
import { MorningStep } from './MorningStep'

interface HoldStepProps {
  board: Board
  /** The markets that are due and not decided, or null when the server could not say which are decided. */
  due: BoardMarket[] | null
  now: boolean
}

/**
 * The fourth step: hold or trade the markets that are due and not decided. Each is a button that opens the market's panel. A person whose saved role may
 * not decide it is told who may, and may change who they are. When the server could not say which markets are decided, it is said in the server's words,
 * and the page never says that every market is decided.
 */
export function HoldStep({ board, due, now }: HoldStepProps) {
  const role = useRoleLine(DECIDE_HOLD_OR_TRADE, 'holds or trades')
  if (!role.allowed) return <MorningStep name="Hold or trade" now={now} status={role.line} action={<ChangeWho />} />
  if (due === null) return <MorningStep name="Hold or trade" now={now} status={<Unread part="decisions" problems={board.problems} />} />
  return (
    <MorningStep name="Hold or trade" now={now} status={due.length === 0 ? 'Every market that is due is decided.' : 'Due and not decided:'}>
      {due.length > 0 && <DueMarkets markets={due} />}
    </MorningStep>
  )
}
