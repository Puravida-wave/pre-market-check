import type { UseQueryResult } from '@tanstack/react-query'
import { formatUtc } from '@shared/lib/format'
import type { AgentRunRecord, Logs } from '../../api/logs'
import type { Pipeline } from '../../api/pipeline'
import { DataTable, type TableColumn } from '../../components/DataTable'
import { NOT_RECORDED } from '../../components/NotRecorded'
import { Part } from '../../components/Part'
import { ReadingLine } from '../../components/ReadingLine'
import type { Opens } from '../../components/RowDetail'
import { outcomeWords } from '../../components/runOutcome'
import { Said } from '../../components/Said'
import { Unread } from '../../components/Unread'
import { keyOfRun, modelsWords, startedWords } from './runWords'
import { runAgainstLimits } from './usage'

type EarlierRun = Pipeline['history'][number]

/** What one run used against what it was allowed, from the run's own limits, never today's. Each figure is the server's, in its own words and unit. */
const used = (run: AgentRunRecord): string => runAgainstLimits(
  { turns: run.turns, time: run.time_used, cost: run.cost_usd },
  { turns: run.limits?.max_turns ?? null, time: run.time_allowed, usd: run.limits?.max_budget_usd ?? null },
)

const RUN_COLUMNS: TableColumn<AgentRunRecord>[] = [
  { head: 'Started', names: true, cell: (run) => <Said words={startedWords(run)} /> },
  { head: 'How it ended', cell: outcomeWords },
  { head: 'Used, against what it was allowed', cell: used },
  { head: 'Models', cell: (run) => <Said words={modelsWords(run)} /> },
]

const EARLIER_COLUMNS: TableColumn<EarlierRun>[] = [
  { head: 'Run', names: true, cell: (run) => <span className="mono">{run.run_id}</span> },
  { head: 'Started', cell: (run) => formatUtc(run.started_at) },
  { head: 'Phase', cell: (run) => run.phase },
  { head: 'Judged at', cell: (run) => run.at ?? 'each market at its own time' },
]

const RUN_OPENS: Opens<AgentRunRecord> = { title: (run) => startedWords(run) ?? NOT_RECORDED }
const EARLIER_OPENS: Opens<EarlierRun> = { title: (run) => run.run_id }

/**
 * One card: the runs of the agents for the day, oldest first, as GET /logs holds them (when each started and how it ended, what it used against what
 * it was allowed, and its models), and under them the earlier runs of the day, as GET /pipeline lists them. The cost is Claude Code's estimate, not a
 * bill. A run the server lists twice is shown twice, as it came.
 */
export function RunsPart({ logs, history }: { logs: UseQueryResult<Logs>; history: readonly EarlierRun[] }) {
  const runs = logs.data?.agent_runs
  const read = runs === undefined || runs === null ? null : runs
  return (
    <Part title="Runs of the agents" note="The cost is Claude Code's estimate, not a bill.">
      <ReadingLine query={logs} what="the runs of the agents" />
      {logs.data !== undefined && runs === null && <Unread part="agent_runs" problems={logs.data.problems} />}
      {read !== null && read.length === 0 && <p className="dx-none">The agents have not run for this day.</p>}
      {read !== null && read.length > 0 && <DataTable<AgentRunRecord> rows={read} keyOf={keyOfRun} columns={RUN_COLUMNS} opens={RUN_OPENS} />}
      <h3 className="dx-subhead">Earlier runs</h3>
      {history.length === 0
        ? <p className="dx-none">No earlier run is on record for this day.</p>
        : <DataTable<EarlierRun> rows={history} keyOf={(run) => run.run_id} columns={EARLIER_COLUMNS} opens={EARLIER_OPENS} />}
    </Part>
  )
}
