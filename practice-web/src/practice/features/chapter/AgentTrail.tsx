import { useState } from 'react'
import { Disclosure } from '../../../shared/ui/ui'
import type { TrailStep } from '../../happened/trail'

/** What the agent did with the files a finding cites: which call read what, in order, and any call the guard stopped. Closed until a person opens it. */
export function AgentTrail({ steps }: { steps: TrailStep[] }) {
  const [open, setOpen] = useState(false)
  return (
    <Disclosure title="What the agents did" open={open} onToggle={setOpen}>
      <p className="hood-caption">The calls the agents made on the files this finding cites, in the order they made them.</p>
      {steps.length === 0 ? (
        <p className="hood-none">Nothing in the activity log touched these files yet.</p>
      ) : (
        <ol className="trail" aria-label="What the agents did, in order">
          {steps.map((s) => (
            <li key={s.seq} data-blocked={s.blocked || undefined}>
              <span className="trail-at num">{s.at}</span>
              <span className="trail-who">{s.who}</span>
              <span className="trail-word">{s.word}</span>
              <span className="trail-text">{s.text}</span>
            </li>
          ))}
        </ol>
      )}
    </Disclosure>
  )
}
