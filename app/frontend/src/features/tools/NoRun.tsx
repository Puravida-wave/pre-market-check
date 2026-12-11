import { RunChecksButton } from './RunChecksButton'
import { ToolProgress } from './ToolProgress'
import './tools.css'

/**
 * The card of a day that has no run, under the sentence that already says so: the checks run from here, under the name a person gives. The server
 * refuses a name nobody saved, in its own words.
 */
export function NoRun() {
  return (
    <section className="dx-part" aria-label="Nothing ran yet">
      <div className="dx-actions"><RunChecksButton /></div>
      <ToolProgress tools={['checks']} />
    </section>
  )
}
