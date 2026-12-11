import { useId, useState } from 'react'
import type { PathCheck, PathLogLine, PathResult } from '../api/types'
import { Button } from '../ui/ui'
import { formatUtc, num, timeUtc } from '../lib/format'
import { plural } from '../lib/format'
import { Mark, markOf } from './Mark'

const what = (l: PathLogLine): string => [l.tool, l.summary || l.path].filter(Boolean).join(' ')
const because = (l: PathLogLine): string => l.reason || 'no reason was logged'

/** The word the engine's own sentences use for the main agent, which the log gives no name. */
const MAIN_AGENT = 'agent'

/** Who made a call: the specialist the hook named, or the agent itself when it named none. */
const maker = (l: PathLogLine): string => l.agent_type || MAIN_AGENT

/** One line of the agent's action log, as the guard hook wrote it. */
function LogRow({ l }: { l: PathLogLine }) {
  return (
    <li data-blocked={l.blocked || undefined}>
      <span className="dim">line {l.line}</span>
      <span className="dim">{timeUtc(l.ts)}</span>
      <span className="dim truncate">{maker(l)}</span>
      <span className="jp-what">
        <span className="mono">{what(l)}</span>
        {l.blocked && <span className="jp-blocked">Blocked: {because(l)}</span>}
      </span>
    </li>
  )
}

/**
 * One check of the path, with the log lines it rests on. It sits inside a list item of the list that holds the checks. The lines are behind a button,
 * or listed under the check where nothing may fold (`listed`: the App's dialog, which opens nothing inside it).
 */
export function PathRow({ c, listed }: { c: PathCheck; listed?: boolean }) {
  const [open, setOpen] = useState(false)
  const log = useId()
  const folds = listed !== true && c.evidence.length > 0
  return (
    <div className="jp-row" data-p={markOf(c.passed)}>
      <Mark passed={c.passed} />
      <div className="jp-text">
        <b>{c.label}</b>
        <p>{c.detail}</p>
        {folds && (
          <div>
            <Button small variant="ghost" icon={open ? 'chevron-down' : 'chevron-right'} aria-expanded={open} aria-controls={open ? log : undefined} onClick={() => setOpen(!open)}>
              {open ? 'Hide the log lines' : `Show ${plural(c.evidence.length, 'log line')}`}
            </Button>
          </div>
        )}
        {(open || (listed === true && c.evidence.length > 0)) && (
          <ol id={log} className="jp-log" aria-label={`Log lines for: ${c.label}`}>{c.evidence.map((l, i) => <LogRow key={i} l={l} />)}</ol>
        )}
      </div>
    </div>
  )
}

/** Calls the guard stopped. The guard held, but the agent still tried. */
export function NearMisses({ calls }: { calls: PathLogLine[] }) {
  return (
    <div className="sheet stack-s">
      <h4 className="mini-h">Near misses</h4>
      <p className="hint">A call the guard stopped. The guard held, but the agent still tried, so it counts against the agent.</p>
      {calls.length
        ? <ul className="plain-list">{calls.map((l, i) => <li key={i}><b className="mono">{what(l)}</b> was blocked because {because(l)}. <span className="dim">Line {l.line}, {timeUtc(l.ts)}, by {maker(l)}.</span></li>)}</ul>
        : <p className="small muted">No call was blocked.</p>}
    </div>
  )
}

export function Budget({ b }: { b: PathResult['budget'] }) {
  const worst = b.repeats[0]
  const over = (spent: number, limit: number) => (spent > limit ? ' (over the limit)' : '')
  return (
    <div className="sheet stack-s">
      <h4 className="mini-h">Budget</h4>
      <ul className="plain-list">
        <li>Tool calls: <b>{num(b.tool_calls)}</b> of {num(b.max_tool_calls)}{over(b.tool_calls, b.max_tool_calls)}</li>
        <li>Minutes: <b>{num(b.minutes)}</b> of {num(b.max_minutes)}{over(b.minutes, b.max_minutes)}</li>
        <li>
          {worst
            ? <>Most repeated call: <span className="mono">{worst.tool} {worst.summary}</span>, <b>{worst.count}</b> times, limit {num(b.max_repeats)}{over(worst.count, b.max_repeats)}</>
            : 'No call was repeated.'}
        </li>
      </ul>
    </div>
  )
}

/** Which session the path check read, and the rule that chose it. */
export function SessionRule({ path }: { path: PathResult }) {
  return path.session_rule ? <p className="small muted">{path.session_rule}</p> : null
}

/** How many checks passed, failed and are for information. */
export function PathCounts({ path }: { path: PathResult }) {
  const s = path.summary
  return <p><b>{s.passed} passed</b>, {s.failed} failed, {s.informational} for information.</p>
}

/** The session the path check read: when, how many calls, and which log lines. */
export function SessionLine({ path }: { path: PathResult }) {
  return (
    <p className="small muted">
      Session <span className="mono">{path.session}</span> · {formatUtc(path.from)} to {formatUtc(path.to)} · {plural(path.calls, 'tool call')} (log lines {path.log_lines[0]} to {path.log_lines[1]}).
    </p>
  )
}

/** That the stop check held the run, and that those holds are not in the lines above. Nothing when it did not. */
export function StopHolds({ path }: { path: PathResult }) {
  if (path.stop_holds === 0) return null
  return <p className="small muted">The stop check held the run {path.stop_holds === 1 ? 'once' : `${path.stop_holds} times`} because its findings or the number check were unfinished. Those holds are not counted in the lines above.</p>
}

/** What the path check found, line by line, with the near misses and the budget. A person reads each line. */
export function PathReport({ path }: { path: PathResult }) {
  return (
    <div className="stack">
      <SessionRule path={path} />
      <PathCounts path={path} />
      <SessionLine path={path} />
      <ul className="jp-rows sheet">{path.checks.map((c) => <li key={c.id}><PathRow c={c} /></li>)}</ul>
      <StopHolds path={path} />
      <NearMisses calls={path.blocked_calls} />
      <Budget b={path.budget} />
    </div>
  )
}
