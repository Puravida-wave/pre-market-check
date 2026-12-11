import type { StepWho } from '../../api/pipeline'
import { WHO_MEANS } from '../../lib/stepWords'

const WHO: StepWho[] = ['code', 'agent', 'person']

/** What each mark means: Code, the AI and a person, each with its swatch, its name and its few words. */
export function WhoLegend() {
  return (
    <dl className="dx-rs-key" aria-label="What the marks mean">
      {WHO.map((who) => (
        <div key={who}>
          <dt><span className="dx-rs-swatch" data-who={who} aria-hidden="true" /><span data-who={who}>{WHO_MEANS[who].title}</span></dt>
          <dd>{WHO_MEANS[who].means}</dd>
        </div>
      ))}
    </dl>
  )
}
