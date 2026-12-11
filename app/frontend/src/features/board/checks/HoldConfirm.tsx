import { useMeta } from '../../../api/meta'
import { DecisionDialog } from '../../../components/DecisionDialog'
import { DecisionForm } from '../../../components/DecisionForm'
import { EmptyOr } from '../../../components/EmptyOr'
import type { Decision, Pin } from '../../../lib/useDecision'
import type { BoardMarket } from '../types'
import type { HoldOrTrade } from './HoldChoice'

/** What was opened: hold or trade, the market as the person read it, and its digest (`pin`). The decision is sent on that digest and no other. */
export interface Opening extends Pin {
  decision: HoldOrTrade
  market: BoardMarket
}

/**
 * The second step: read what is open on the market, then confirm under your own name. Nothing is sent. The dialog is made from the choice that opened
 * it, with the market as it was read then: when the market moves under it, or the server says 409 `board_changed`, the confirm is off.
 */
export function HoldConfirm({ decision }: { decision: Decision<Opening> }) {
  const mode = useMeta().data?.mode
  return (
    <DecisionDialog
      target={decision.target}
      title={(opened) => `${opened.decision === 'hold' ? 'Hold' : 'Trade'} ${opened.market.name}`}
      onClose={decision.close}
    >
      {(opened) => (
        <DecisionForm action={`Confirm ${opened.decision}`} tone="primary" decision={decision}>
          <h3 className="mini-h">What is open on {opened.market.name}</h3>
          {opened.market.blockers.length > 0
            ? (
              <ul className="plain-list">
                {opened.market.blockers.map((blocker) => (
                  <li key={blocker.item}>
                    <b>{blocker.blocks ? 'BLOCKER' : 'NEEDS A LOOK'}</b> {blocker.text} Owner: <EmptyOr text={blocker.owner} word="not set" />.
                  </li>
                ))}
              </ul>
            )
            : <p>Nothing is listed for {opened.market.name}.</p>}
          <p className="hint">This records your decision {mode === 'sandbox' ? 'in the sandbox copy only' : "on the desk's record"}, under your name.</p>
        </DecisionForm>
      )}
    </DecisionDialog>
  )
}
