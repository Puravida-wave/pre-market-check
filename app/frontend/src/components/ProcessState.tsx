import type { ProcessState as State } from '../api/processes'
import { STATE_WORD } from '../lib/processWords'
import './process.css'

/** Where a process stands: a small word in the theme's status colour (running blue, done green, failed red, stopped amber). */
export function ProcessState({ state }: { state: State }) {
  return <span className="dx-proc-state" data-state={state}>{STATE_WORD[state]}</span>
}
