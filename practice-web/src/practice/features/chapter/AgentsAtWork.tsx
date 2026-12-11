import type { ActivityEvent, AgentStatus } from '../../../shared/api/types'
import { isBlocked, timeUtc } from '../../../shared/lib/format'
import { whoOf } from './calls'

/** How many of the agents' last calls are shown. */
const LAST_CALLS = 14

/**
 * THE AGENTS' REASONING: what the lead agent last said, in its own words, and the calls it and its helpers are making, each with who made it, from the
 * guard's log. It moves while they work. The page hands it only the calls of a run started in this visit, and no agent at all before one. Nothing
 * here is written by hand.
 */
export function AgentsAtWork({ agent, activity }: { agent: AgentStatus | null; activity: ActivityEvent[] }) {
  const calls = activity.filter((e) => e.source === 'hook' || e.source === 'agent').slice(-LAST_CALLS)
  const words = agent?.last_text?.trim()
  return (
    <section className="agents-work" aria-label="The agents' reasoning">
      <h2 className="eyebrow">The agents' reasoning<span className="support-note"> · {agent?.running ? 'working now' : words ? 'their last run' : 'not started'}</span></h2>
      {words ? <p className="agents-words">{words}</p> : <p className="happened-todo">Nothing yet. Start the run, and the lead agent's words and every call it and its helpers make appear here.</p>}
      {calls.length > 0 && (
        <ol className="evidence-log">
          {calls.map((e) => (
            <li key={e.seq} data-blocked={isBlocked(e) || undefined}>
              <span className="evidence-time">{timeUtc(e.ts)}</span> <b>{whoOf(e, 'lead')}</b> {e.text}
              {isBlocked(e) && <span className="chip log-blocked">stopped</span>}
            </li>
          ))}
        </ol>
      )}
    </section>
  )
}
