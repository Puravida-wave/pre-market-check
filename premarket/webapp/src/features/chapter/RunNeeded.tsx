import { AGENT_TAKES, START_TASK, chapterOf } from '../../chapters/content'
import type { RunGap } from '../../happened/runGap'
import { formatRoute } from '../../lib/route'

const NOTHING = 'This exercise has nothing to read yet.'

/** Why there is nothing to read, in the page's words, or in the server's own for a start that is on record. */
function wordsOf(gap: RunGap): string {
  if (gap.kind === 'not_started') return 'The full run has not been started, so this exercise has nothing to read yet.'
  if (gap.kind === 'working') return `The agents are working now, so this exercise has nothing to read yet. They take ${AGENT_TAKES} from the start.`
  return `${gap.reason}${gap.at ? ` That was recorded at ${gap.at}.` : ''} ${NOTHING}`
}

/**
 * The one line of a task that reads the full run, while the day has no findings: why there is nothing to read, and the way to the task that starts the
 * run, named by its own title and button. While the agents work in this app there is nothing to press: the line says how long they take. A start
 * that is on record and has not ended may still be at work in another terminal, so the way to Start is given for when it is not. The line shows
 * nothing once the findings are there.
 */
export function RunNeeded({ gap }: { gap: RunGap | null }) {
  if (!gap) return null
  const start = chapterOf(START_TASK.chapter).tasks[START_TASK.task - 1]!
  const open = gap.kind === 'attempt' && gap.open
  return (
    <p className="run-needed" role="status" data-gap={gap.kind}>
      {wordsOf(gap)}
      {gap.kind !== 'working' && <> {open ? 'If nothing is working on it any more, go' : 'Go'} to <a href={formatRoute({ view: 'chapter', ...START_TASK })}>{start.title}</a>: press {start.action?.label} there, or use the saved run.</>}
    </p>
  )
}
