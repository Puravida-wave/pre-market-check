import type { ProcessDetail } from '../../api/processes'
import { ProcessState } from '../../components/ProcessState'
import { ProcessSteps } from '../../components/ProcessSteps'
import { useScreen } from '../../app/layout/useScreen'
import { secondsWords } from '../../lib/processWords'
import { DoneLine } from './DoneLine'
import { awayFrom, MADE } from './toolLinks'
import { TITLE, WORKING } from './toolWords'
import type { ToolResult } from './useTools'
import type { ToolName } from './toolWords'
import './tools.css'

interface ProgressBodyProps {
  tool: ToolName
  busy: boolean
  result: ToolResult | null
  /** The process the tool started, once the server lists it. */
  process: ProcessDetail | undefined
}

/**
 * What a tool's block says: its name and where it stands in a word, the seconds the server counted, the server's sentence for the process, the tool's
 * own words once it has answered, then the steps (the process's, ticking with what each found; or the lines of the answer) and, when it is done, the way
 * to what it made, left out the screen the person is on. A process that is done is said in one line, its sentence and the run id, with its steps
 * behind a plain button; one that runs or failed shows its steps. The words are the server's; this adds none of its own about how far it got.
 */
export function ProgressBody({ tool, busy, result, process }: ProgressBodyProps) {
  const links = awayFrom(MADE[tool], useScreen().id)
  const refused = result !== null && result.tone === 'error'
  const notice = result !== null && result.tone === 'notice'
  const state = process === undefined ? (busy ? 'running' : refused ? 'failed' : 'done') : process.state
  const sentence = process === undefined ? (busy ? WORKING[tool] : null) : process.sentence
  const ended = !busy && state !== 'running' && !refused && !notice
  const steps = process === undefined ? null : process.steps
  const folded = ended && state === 'done' && sentence !== null && steps !== null
  const said = result !== null && result.text !== sentence ? result.text : null
  const own = folded && result !== null && result.run !== undefined ? null : said
  return (
    <>
      <p className="dx-proc-top">
        <b>{process === undefined ? TITLE[tool] : process.title}</b>
        {!notice && <ProcessState state={state} />}
        {process !== undefined && <span className="dx-meta">{secondsWords(process.seconds)}</span>}
      </p>
      {folded && <DoneLine sentence={sentence} run={result?.run} steps={steps} />}
      {!folded && sentence !== null && <p>{sentence}</p>}
      {own !== null && <p className="dx-progress-own">{own}</p>}
      {!folded && steps !== null && <ProcessSteps steps={steps} />}
      {steps === null && result !== null && result.lines.length > 0 && (
        <ul className="plain-list">{result.lines.map((line) => <li key={line.key}>{line.text}</li>)}</ul>
      )}
      {ended && <p className="dx-progress-made">{links.map((link) => <a key={link.href} href={link.href}>{link.words}</a>)}</p>}
    </>
  )
}
