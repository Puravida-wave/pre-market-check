import type { LogRow } from '../../../api/logs'
import { DataTable } from '../../../components/DataTable'
import { Said } from '../../../components/Said'
import { WhoMark } from '../../../components/WhoMark'
import { hrefOf } from '../../../lib/hash'
import { MARK_OF, rowTime } from '../../../lib/logRows'
import { GuardSaid } from './GuardSaid'

/**
 * The calls and the runs of the agents of one run, newest first, as the day's timeline has them when it is asked for newest first: its time, who, what
 * it did and what the guard said. A call that is added comes in at the top of the first page, where the person is looking, and the older ones go down.
 */
export function AgentCalls({ rows }: { rows: readonly LogRow[] }) {
  return (
    <DataTable<LogRow>
      rows={rows}
      label="The calls of the run"
      keyOf={(row) => String(row.n)}
      opens={{ title: (row) => row.text, more: () => <a className="dx-drawer-link" href={hrefOf('logs')}>Open the logs →</a> }}
      columns={[
        { head: 'Time', cell: (row) => <Said words={rowTime(row.at)} /> },
        { head: 'Who', cell: (row) => <><WhoMark who={MARK_OF[row.kind]} />{' '}{row.who}</> },
        { head: 'What it did', opener: true, cell: (row) => row.text },
        { head: 'What the guard said', cell: (row) => <GuardSaid row={row} /> },
      ]}
    />
  )
}
