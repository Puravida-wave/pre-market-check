import { useApprovals } from '../../../api/approvals'
import { useLive } from '../../../api/live'
import { useMorning } from '../../../api/morning'
import { Part } from '../../../components/Part'
import { ReadingLine } from '../../../components/ReadingLine'
import { useDay } from '../../../lib/day'
import type { Board } from '../types'
import { agentsStatus } from './agentsStatus'
import { AgentsStep } from './AgentsStep'
import { ChecksStep } from './ChecksStep'
import { DecideStep } from './DecideStep'
import { marketsDue } from './marketsDue'
import { HoldStep } from './HoldStep'
import { stepNow } from './stepNow'
import './morning.css'

/**
 * Your morning, under the line of how fresh the data is and above the markets: four steps, each with where it stands and its one action, the step a person
 * is at marked. The checks (Run the checks stands above), the agents (run, watch, stop), what waits to be decided (the count and the way to To decide),
 * and the markets to hold or trade. Everything is the server's: the morning, the board and what runs now. It holds the count and the link that
 * Needs you held, so nothing is said twice.
 */
export function YourMorning({ board }: { board: Board }) {
  const morning = useMorning()
  const live = useLive(useDay())
  const approvals = useApprovals()
  if (morning.data === undefined) return <Part title="Your morning"><ReadingLine query={morning} what="your morning" /></Part>
  const agents = agentsStatus(morning.data.agent, live.data?.running)
  const due = marketsDue(board)
  const now = stepNow({ checked: morning.data.run !== null, agents: agents.kind, waiting: approvals.count, due: due === null ? null : due.length })
  return (
    <Part title="Your morning">
      <ol className="dx-morning">
        <ChecksStep run={morning.data.run} now={now === 'checks'} />
        <AgentsStep status={agents} read={live.dataUpdatedAt} now={now === 'agents'} />
        <DecideStep agent={board.agent} now={now === 'decide'} />
        <HoldStep board={board} due={due} now={now === 'hold'} />
      </ol>
    </Part>
  )
}
