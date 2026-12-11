import { DECIDE_HOLD_OR_TRADE } from '@shared/lib/permissions'
import { useServerLost } from '../../../api/serverLost'
import { useRoleLine } from '../../../components/useRoleLine'
import { ChangeWho } from '../../who/ChangeWho'
import type { BoardMarket } from '../types'
import { HoldChoice, type HoldOrTrade } from './HoldChoice'
import { holdOrTradeOff } from './holdOrTradeOff'

interface HoldButtonsProps {
  market: BoardMarket
  onChoose: (decision: HoldOrTrade) => void
  /** Closes the panel or dialog these buttons stand in, so that Change who you are opens its form on the page and not inside it. */
  beforeWho: () => void
}

/**
 * Hold or trade, the first of two steps. It is on only for a saved person whose role may decide it, and for a market the server says can be decided
 * now (`decidable`); otherwise it says why, and the two buttons are drawn alike. When it is the role, the line says who may and who the person is saved
 * as, and Change who you are opens the form where they say it.
 */
export function HoldButtons({ market, onChoose, beforeWho }: HoldButtonsProps) {
  const role = useRoleLine(DECIDE_HOLD_OR_TRADE, `holds or trades ${market.name}`)
  const lost = useServerLost()
  const why = holdOrTradeOff({ allowed: role.allowed, notAllowed: role.line, market, lost })
  return <HoldChoice market={market} why={why} onChoose={onChoose} changeWho={role.allowed ? undefined : <ChangeWho before={beforeWho} />} />
}
