import { Button } from '@shared/ui/ui'
import { useId, type ReactNode } from 'react'
import type { BoardMarket } from '../types'

export type HoldOrTrade = 'hold' | 'trade'

interface HoldChoiceProps {
  market: BoardMarket
  why: string | null
  onChoose: (decision: HoldOrTrade) => void
  /** The button that opens the form of who you are, when the reason the buttons are off is the person's role. */
  changeWho?: ReactNode
}

/**
 * The two buttons of a market's first step, drawn alike when they are off, with the one sentence that says why. When both can be pressed the main
 * button is Hold while a blocker the server lists stands, and Trade only when nothing stops the market: the riskier choice is never the easy one.
 */
export function HoldChoice({ market, why, onChoose, changeWho }: HoldChoiceProps) {
  const reason = useId()
  const stands = market.blockers.some((blocker) => blocker.blocks)
  const described = why === null ? undefined : reason
  return (
    <div className="dx-hold" role="group" aria-label={`Hold or trade ${market.name}`}>
      <Button variant={why === null && stands ? 'primary' : 'default'} unavailable={why !== null} aria-describedby={described} onClick={() => onChoose('hold')}>
        Hold {market.name}
      </Button>
      <Button
        variant={why === null && !stands ? 'primary' : 'default'}
        unavailable={why !== null}
        aria-describedby={described}
        onClick={() => onChoose('trade')}
      >
        Trade {market.name}
      </Button>
      {why !== null && <p id={reason} className="dx-meta">{why}</p>}
      {changeWho}
    </div>
  )
}
