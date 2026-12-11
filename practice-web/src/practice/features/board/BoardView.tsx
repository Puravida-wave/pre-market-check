import { useState, type ReactNode } from 'react'
import { api } from '../../../shared/api'
import { ApiError, plainMessage } from '../../../shared/api/errors'
import type { Board, BoardBlocker, BoardMarket } from '../../../shared/api/types'
import { DECIDE_HOLD_OR_TRADE } from '../../../shared/lib/permissions'
import { Button, ErrorState, Notice, Skeleton } from '../../../shared/ui/ui'
import type { Chip } from '../../happened/types'
import { bigNumbers, capital } from '../../../shared/lib/format'
import { useAsync } from '../../../shared/hooks/useAsync'
import { validateApprover } from '../../../shared/lib/validation'
import { labelsThatMay, mayDo, roleLabel, useDesk } from '../../state/desk'
import { useLive } from '../../state/live'
import { useName } from '../../state/name'
import { CiteChip } from '../chapter/CiteChip'
import { Tag } from '../chapter/Tag'
import type { FileTarget } from '../files/FilesTab'
import { AgentLine } from '../run/AgentLine'

/** What the board says when the checks have not run, or have not run to the end. The server says it with a step number: here it is said in desk words. */
const BOARD_PROBLEMS: Record<string, string> = {
  no_run: 'The checks have not run yet, so the board has nothing to show. Run them in chapter 1 and the board fills in.',
  run_not_finished: 'The checks did not run to the end, so the board has nothing to show yet. Run them again in chapter 2 and the board fills in.',
}

/** The board of the day, or the plain sentence for why there is none. */
function loadBoard(day: string): Promise<Board> {
  return api.board(day).catch((e: unknown) => {
    throw e instanceof ApiError && BOARD_PROBLEMS[e.code] ? new ApiError(e.status, e.code, BOARD_PROBLEMS[e.code]!) : e
  })
}

/** A market's status in words. A market that is open or due, with nothing stopping it and nothing to see, is simply ready. */
function statusChip(market: BoardMarket): Chip {
  switch (market.status) {
    case 'not_ready': return { label: 'Not ready', tone: 'attention' }
    case 'ready_with_exceptions': return market.blockers.length ? { label: 'Ready with exceptions', tone: 'attention' } : { label: 'Ready', tone: 'good' }
    case 'not_due_yet': return { label: 'Not due yet', tone: 'quiet' }
    case 'closed': return { label: 'Closed', tone: 'quiet' }
  }
}

/** What the agents said about the item, apart from what code said: their words only once the number check passed on them, else why there are none. */
function AgentsNote({ blocker }: { blocker: BoardBlocker }) {
  if (blocker.note_checked && blocker.agent_note) return <p className="board-agent"><span className="note-label">AGENTS</span>{blocker.agent_note}</p>
  if (blocker.note_held) return <p className="board-agent board-late">{blocker.note_held}</p>
  if (blocker.looked_into) return <p className="board-agent board-late">The agents wrote about this. Their note has not passed the number check yet.</p>
  return <p className="board-agent board-late">Not looked into yet.</p>
}

function Blocker({ blocker, onOpenFile }: { blocker: BoardBlocker; onOpenFile: (target: FileTarget) => void }) {
  return (
    <li className="board-blocker">
      <p className="board-blocker-text"><span className="note-label">CODE</span>{blocker.text}</p>
      {blocker.file && blocker.line !== null && (
        <CiteChip cite={{ text: `${blocker.file} · line ${blocker.line}`, open: { file: blocker.file, line: blocker.line } }} onOpenFile={onOpenFile} />
      )}
      <p className="board-blocker-meta">Owner <b>{blocker.owner || 'not set'}</b>{blocker.next_step && <> · Next: {blocker.next_step}</>}</p>
      <AgentsNote blocker={blocker} />
    </li>
  )
}

/** One list of a market: what stops it, or what the desk wants to see without it stopping the market. */
function Items({ title, items, onOpenFile }: { title: string; items: BoardBlocker[]; onOpenFile: (target: FileTarget) => void }) {
  if (!items.length) return null
  return (
    <>
      <h4 className="board-list-title">{title}</h4>
      <ul className="board-blockers">{items.map((b) => <Blocker key={b.item} blocker={b} onOpenFile={onOpenFile} />)}</ul>
    </>
  )
}

/** One market: its status, set by code, what stops it, and what the desk wants to see. */
function Market({ market, onOpenFile, decision }: { market: BoardMarket; onOpenFile: (target: FileTarget) => void; decision: ReactNode }) {
  const stops = market.blockers.filter((b) => b.blocks)
  const sees = market.blockers.filter((b) => !b.blocks)
  return (
    <section className="board-market" aria-label={market.name} data-status={market.status}>
      <p className="board-market-head"><b>{market.name}</b><Tag chip={statusChip(market)} /></p>
      <Items title="Stops this market" items={stops} onOpenFile={onOpenFile} />
      <Items title="To see, not stopping it" items={sees} onOpenFile={onOpenFile} />
      {market.status === 'not_ready' && !stops.length && <p className="board-none">No blockers.</p>}
      {decision}
    </section>
  )
}

/** Hold or trade for a market, by the execution trader, under their name. The server decides who may: it answers with one sentence when the role may not. */
function Decide({ market, onDecided }: { market: BoardMarket; onDecided: (board: Board) => void }) {
  const may = useDesk((s) => mayDo(s, DECIDE_HOLD_OR_TRADE))
  const role = useDesk((s) => roleLabel(s))
  const allowed = useDesk((s) => labelsThatMay(s.desk, DECIDE_HOLD_OR_TRADE)[0] ?? 'another role')
  const me = useDesk((s) => s.me)
  const [by, setBy] = useName()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const send = async (decision: 'hold' | 'trade') => {
    const problem = validateApprover(by)
    if (problem) return setError(problem)
    setBusy(true)
    setError(null)
    try {
      onDecided(await api.decideBoard({ market: market.mic, decision, by: by.trim() }))
    } catch (e) {
      setError(plainMessage(e))
    } finally {
      setBusy(false)
    }
  }
  if (may === false) return <p className="board-none">Only {allowed} may decide hold or trade, and {me?.name} is saved as {role}.</p>
  return (
    <div className="board-decide">
      <input className="input" autoComplete="off" value={by} placeholder="Your name" aria-label={`Your name, for ${market.name}`} onChange={(e) => setBy(e.target.value)} />
      <Button small busy={busy} onClick={() => void send('hold')}>Hold {market.name}</Button>
      <Button small variant="primary" busy={busy} onClick={() => void send('trade')}>Trade {market.name}</Button>
      {error && <Notice tone="danger">{error}</Notice>}
    </div>
  )
}

/** Whether a market is open for a decision: the server answers `nothing_to_decide` for one that is closed or not due yet. */
const canDecide = (market: BoardMarket): boolean => market.status === 'not_ready' || market.status === 'ready_with_exceptions'

function Body({ board, onOpenFile, onChange }: { board: Board; onOpenFile: (target: FileTarget) => void; onChange: (board: Board) => void }) {
  return (
    <>
      <AgentLine agent={board.agent} />
      <div className="board-markets">
        {board.markets.map((m) => <Market key={m.mic} market={m} onOpenFile={onOpenFile} decision={canDecide(m) ? <Decide market={m} onDecided={onChange} /> : null} />)}
      </div>
      <section className="board-borrow" aria-label="Borrow">
        <h3 className="eyebrow">Borrow, across the markets</h3>
        {board.borrow.length ? <ul>{board.borrow.map((r) => <li key={r.bank}><b>{r.bank}</b>{' '}<span className="board-state">{capital(r.state.replace(/_/g, ' '))}</span>{' '}{bigNumbers(r.text)}</li>)}</ul> : <p className="board-none">No borrow lines yet.</p>}
      </section>
      {board.decisions.length > 0 && (
        <section className="board-decisions" aria-label="Decisions">
          <h3 className="eyebrow">Decided</h3>
          <ul>{board.decisions.map((d, i) => <li key={`${d.market}-${d.recorded_at}-${i}`}>{d.decision === 'hold' ? 'Hold' : 'Trade'} {board.markets.find((m) => m.mic === d.market)?.name ?? d.market}, by <b>{d.by}</b>{d.at && `, ${d.at}`}.</li>)}</ul>
        </section>
      )}
    </>
  )
}

/**
 * The 07:55 board: each market with the status code set from the desk's blocking list, what stops it first and what the desk wants to see after, each with
 * its file and line, the owner and the next step, and the agents' note once there is one. The findings of code are here as soon as the checks are done: an item
 * the agents have not looked into says so, and a line at the top says whether the agents ran, the saved run was loaded, or they are off.
 */
export function BoardView({ day, onOpenFile }: { day: string; onOpenFile: (target: FileTarget) => void }) {
  // The board is made from the files of the day: when they change (the checks, the agents, the saved run, a decision), it is asked for again.
  const version = useLive((s) => s.runs[day]?.data?.version ?? '')
  const board = useAsync(() => loadBoard(day), [day, version])
  return (
    <div className="stack">
      <section className="board" aria-label="The board">
        <h2 className="eyebrow">The board{board.data?.at ? ` · ${board.data.at}` : ''}</h2>
        {board.status === 'error' && !board.data && <ErrorState title="The board is not available yet" message={board.error ?? ''} onRetry={board.reload} />}
        {board.status === 'loading' && !board.data && <Skeleton lines={8} height={18} />}
        {board.data && <Body board={board.data} onOpenFile={onOpenFile} onChange={board.set} />}
        <p className="board-foot">The AOMC analyst approves messages. The execution trader decides hold or trade, by name.</p>
      </section>
    </div>
  )
}
