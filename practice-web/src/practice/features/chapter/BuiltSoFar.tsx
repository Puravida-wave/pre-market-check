import { Icon } from '../../../shared/ui/Icon'
import { GUARANTEES, builtSummary, type Earned } from '../../progress/built'

/** The seven things the system has guaranteed, each ticked from real state and never from a click. */
export function BuiltSoFar({ earned }: { earned: Earned }) {
  return (
    <section aria-label="Built so far">
      <h3 className="eyebrow">Built so far</h3>
      <ul className="built-list">
        {GUARANTEES.map((g) => (
          <li key={g.id} data-earned={earned[g.id] || undefined}>
            <span className="tick" aria-hidden="true">{earned[g.id] && <Icon name="check" size={12} strokeWidth={3} />}</span>
            <span>{g.label}<span className="sr-only">{earned[g.id] ? ', done' : ', not yet'}</span></span>
          </li>
        ))}
      </ul>
      <p className="built-summary">{builtSummary(earned)}</p>
    </section>
  )
}
