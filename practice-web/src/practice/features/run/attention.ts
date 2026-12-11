import type { AgentStatus, RunState } from '../../../shared/api/types'
import { agentFailure } from '../../happened/agentFailure'
import { durationText } from '../../../shared/lib/format'
import { waitingDrafts } from '../review/waiting'
import { plural } from '../../../shared/lib/format'
import { flagSummary, stepResult, title } from './timelineModel'

interface Attention {
  tone: 'idle' | 'run' | 'wait' | 'fail' | 'done'
  text: string
  /** The one button next to the sentence. */
  action: { id: 'engine' | 'review'; label: string } | null
}

interface Input {
  day: string
  run: RunState | null
  agent: AgentStatus | null
  /** The time now, in milliseconds. A parameter so the sentence can be tested. */
  now: number
}

/** The one sentence at the top of the system view: what needs a person, or what is going on. */
export function attention({ day, run, agent, now }: Input): Attention {
  // The last attempt to run the agent failed: that comes before everything else, so nobody is told to press Start without it.
  const stopped = agentFailure(agent, day)
  if (stopped) return { tone: 'fail', text: `${stopped.headline}. ${stopped.lastLine} ${stopped.fix}`, action: null }

  const steps = run?.steps ?? []
  const hasRun = Boolean(run?.run) || steps.some((s) => s.status !== 'idle')
  if (!run || !hasRun) {
    return { tone: 'idle', text: `The system has not run on ${day} yet. Run its checks here.`, action: { id: 'engine', label: 'Run the checks' } }
  }

  if (agent?.running && agent.scenario === day) {
    const step = steps.find((s) => s.status === 'active') ?? steps.find((s) => s.status !== 'done')
    const since = agent.started_at ? Date.parse(agent.started_at) : NaN
    const elapsed = Number.isNaN(since) ? '' : ` It has been going for ${durationText(Math.max(0, (now - since) / 1000))}.`
    return { tone: 'run', text: `The agents are working${step ? ` on "${title(step)}"` : ''}.${elapsed}`, action: null }
  }

  const failed = steps.find((s) => s.status === 'failed')
  if (failed) return { tone: 'fail', text: `"${title(failed)}" failed. ${stepResult(failed, run)}`.trim(), action: null }

  // The number check's third result: a setting changed after the agents wrote. It is not a failure, and it asks for the agents again.
  // A draft that carries nothing out of date can still be decided: the server holds only the drafts that do.
  const stale = steps.find((s) => s.status === 'out_of_date')
  if (stale) {
    const decidable = waitingDrafts(run.drafts).filter((d) => d.blocked.length === 0)
    if (!decidable.length) return { tone: 'wait', text: stale.summary, action: null }
    return { tone: 'wait', text: `${stale.summary} ${plural(decidable.length, 'draft')} can be decided now.`, action: { id: 'review', label: decidable.length === 1 ? 'Review the draft' : 'Review the drafts' } }
  }

  const flags = flagSummary(run)
  const waiting = waitingDrafts(run.drafts)
  if (waiting.length) {
    const what = plural(waiting.length, 'draft')
    return {
      tone: 'wait',
      text: `${what} ${waiting.length === 1 ? 'is' : 'are'} waiting for you.${flags ? ` The checks flagged ${flags}.` : ''}`,
      action: { id: 'review', label: waiting.length === 1 ? 'Review the draft' : 'Review the drafts' },
    }
  }
  if (run.drafts.length) return { tone: 'done', text: `${run.drafts.length === 1 ? 'The draft has' : `All ${run.drafts.length} drafts have`} been decided.`, action: null }

  // The system takes the next step by itself: say what it is, and give no order.
  const next = !run.findings
    ? flags ? 'The agents look into these when the full run starts.' : ''
    : !run.citation_check
      ? 'Next, code checks the quotes.'
      : "Next, Claude's lead agent writes the drafts."
  return { tone: 'idle', text: `${flags ? `The checks flagged ${flags}.` : 'The checks flagged nothing.'}${next ? ` ${next}` : ''}`, action: null }
}
