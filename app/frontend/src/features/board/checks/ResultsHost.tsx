import { createContext, useContext, useState, type ReactNode } from 'react'
import { useOpenDay } from '../../../api/meta'
import { LateRefusal } from '../../../components/LateRefusal'
import { useDecision } from '../../../lib/useDecision'
import { useBoard } from '../queries'
import type { BoardMarket } from '../types'
import type { HoldOrTrade } from './HoldChoice'
import { HoldConfirm, type Opening } from './HoldConfirm'
import type { OpenedCell } from './opened'
import { ResultDialog } from './ResultDialog'

const NO_MARKETS: readonly BoardMarket[] = []

/** What the host gives to the parts of Today: to open the result of a check, and to start Hold or Trade on a market. */
interface Results {
  open: (opened: OpenedCell) => void
  choose: (market: BoardMarket, decision: HoldOrTrade) => void
  /** The market whose panel is open (its mic), and the way to open one or close it: the table of markets and Your morning both open a panel. */
  market: string | null
  select: (mic: string | null) => void
}

const ResultsContext = createContext<Results | null>(null)

/**
 * The one place a result of the procedure is opened from, and the one that holds what opening it leads to: the result in its dialog, and Hold or Trade,
 * which closes the result first and asks in its own dialog. A market's panel opens a result from the rows of its checks (`useOpenResult`) and starts
 * Hold or Trade on the market (`useChoose`), as a result does from its own buttons, so there is one way to open a result and one way to decide.
 */
export function ResultsHost({ children }: { children: ReactNode }) {
  const board = useBoard()
  const day = useOpenDay()
  const markets = board.data?.kind === 'answer' ? board.data.answer.markets : NO_MARKETS
  const [opened, setOpened] = useState<OpenedCell | null>(null)
  const [market, select] = useState<string | null>(null)
  const decision = useDecision<Opening>({
    current: (asked) => markets.find((market) => market.mic === asked.market.mic)?.digest ?? null,
    changedCode: 'board_changed',
    record: (api, asked, by) => api.post('/api/board/decision', {
      body: { day, market: asked.market.mic, decision: asked.decision, by, digest: asked.pin },
    }),
  })
  const choose = (market: BoardMarket, chosen: HoldOrTrade) => {
    setOpened(null)
    decision.open({ decision: chosen, market, pin: market.digest })
  }
  return (
    <ResultsContext value={{ open: setOpened, choose, market, select }}>
      {children}
      <LateRefusal decision={decision} />
      <ResultDialog opened={opened} markets={markets} onChoose={choose} onClose={() => setOpened(null)} />
      <HoldConfirm decision={decision} />
    </ResultsContext>
  )
}

function useResults(): Results {
  const results = useContext(ResultsContext)
  if (results === null) throw new Error('A result was opened outside a ResultsHost: Today provides it.')
  return results
}

/** Opens the result of a check in a region, in the dialog every result opens in. */
export const useOpenResult = (): Results['open'] => useResults().open

/** Starts Hold or Trade on a market: the first step is chosen where the person is, and the second is asked in its own dialog, on the market as it was read. */
export const useChoose = (): Results['choose'] => useResults().choose

/** The market whose panel is open, by its mic, or null. */
export const useSelectedMarket = (): Results['market'] => useResults().market

/** Opens the panel of a market by its mic, or closes it with null: the table's rows and the markets of Your morning open the same panel. */
export const useSelectMarket = (): Results['select'] => useResults().select
