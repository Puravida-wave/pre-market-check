import type { LiveLine, LiveSource } from '../../../api/live'
import type { StepWho } from '../../../api/pipeline'
import { WhoMark } from '../../../components/WhoMark'
import { guardWords } from './liveWords'

/** Who stands behind a line that is not the guard's or a process's output: the code of a step, of the App or of the stop check, an agent, a person. */
const MARK_OF: Record<Exclude<LiveSource, 'guard' | 'output'>, StepWho> = { step: 'code', process: 'code', hook: 'code', agent: 'agent', desk: 'person' }

/**
 * A small chip that says where a line comes from, in a word: Code, AI, Person, the guard with whether it allowed or blocked the call, or the output of a
 * process; and after it the name the server gives (the agent, the person, the stop check), when it gives one. The shape and the word say it, never the
 * colour alone.
 */
export function LineChip({ line }: { line: LiveLine }) {
  const name = line.who !== null && <span className="dx-live-name">{line.who}</span>
  if (line.source === 'output') return <span className="dx-live-chip">Output</span>
  if (line.source === 'guard') {
    return (
      <>
        <span className="dx-live-chip" data-tone={line.tone === 'blocked' ? 'blocked' : 'allowed'}>{guardWords(line.tone)}</span>
        {name}
      </>
    )
  }
  return (
    <>
      <WhoMark who={MARK_OF[line.source]} />
      {name}
    </>
  )
}
