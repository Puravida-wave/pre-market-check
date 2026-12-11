import type { AgentStatus, Schedule, Today } from '../../../shared/api/types'
import { Empty } from '../../../shared/ui/ui'
import { agentFailure } from '../../happened/agentFailure'
import { formatRoute } from '../../lib/route'
import type { RunSlot } from '../../state/live'
import { Drafts } from '../review/Drafts'
import { NextRuns } from '../../../shared/components/NextRuns'
import { timeOf } from '../../../shared/lib/systemStatus'
import { MarketStrip } from './MarketStrip'

/** "Nothing is waiting for you", "One thing is waiting for you", "3 things are waiting for you". */
function waitingLine(n: number): string {
  return n === 0 ? 'Nothing is waiting for you' : n === 1 ? 'One thing is waiting for you' : `${n} things are waiting for you`
}

/** The daily view: what needs a person, with the buttons to decide it, and when the system runs next. Nobody asks Claude anything here. */
export function TodayView({ day, slot, today, schedule, agent }: { day: string; slot: RunSlot | null; today: Today | null; schedule: Schedule | null; agent: AgentStatus | null }) {
  const run = slot?.data ?? null
  const waiting = today?.waiting ?? null
  const next = schedule && !schedule.is_example ? schedule.next : []
  const coming = today?.next_run ?? next[0] ?? null
  const failure = agentFailure(agent, day)
  return (
    <div className="stack today">
      <section className="task-card" aria-label="Today">
        <h2 className="eyebrow">Today</h2>
        <h3 className="task-title">{waiting === null ? 'Waiting for you' : waitingLine(waiting)}</h3>
        <p className="task-body">The system runs by itself. It checks, investigates and drafts. What it cannot do is decide: that is yours, under your own name.</p>
      </section>
      {failure && (
        <section className="happened agent-failed" role="alert" aria-label="The last run of the agents failed">
          <h2 className="eyebrow">The last run of the agents failed</h2>
          <p className="happened-headline">{failure.headline}</p>
          <p>The lead agent said: <code>{failure.lastLine}</code> <span className="dim">(exit code {failure.exitCode})</span></p>
          <p>{failure.fix}</p>
        </section>
      )}
      <MarketStrip run={run} />
      {run && (run.drafts.length > 0 || run.explained.length > 0)
        ? <Drafts drafts={run.drafts} explained={run.explained} scenario={day} judge={run.judge} />
        : <Empty icon="check-circle" title="Nothing to decide yet">Drafts appear here when the system has written them. See <a href={formatRoute({ view: 'system' })}>the system</a> for the steps it takes.</Empty>}
      <section className="happened last-next" aria-label="The last run and the next">
        <div>
          <h2 className="eyebrow">Last run</h2>
          <p>{run?.run ? (run.run.at ? `The checks, every market judged at ${run.run.at}.` : 'The checks, each market judged at its own time.') : 'Nothing has run yet.'}</p>
        </div>
        <div>
          <h2 className="eyebrow">Next run</h2>
          <p>{coming ? <>{coming.job} at <span className="mono">{coming.local ?? timeOf(coming)}</span></> : 'No schedule yet.'}</p>
        </div>
      </section>
      <section className="happened" aria-label="The next runs">
        <h2 className="eyebrow">The next runs</h2>
        {next.length
          ? <NextRuns runs={next} />
          : <p className="happened-todo">No schedule yet. Set when it runs in chapter 8.</p>}
      </section>
    </div>
  )
}
