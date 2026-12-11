import { EmptyOr } from '../../components/EmptyOr'
import { Part } from '../../components/Part'
import { Unread } from '../../components/Unread'
import type { Problem } from '../../lib/problems'
import type { JobCard } from './types'
import './settings.css'

/** The card's title, which also names the right column that holds it. */
export const JOB_CARD = 'Who owns the morning'

/** The lines of the card, each under the words a person reads, in the order the contract names them. */
const LINES: readonly { label: string; of: keyof JobCard }[] = [
  { label: 'Owner', of: 'owner' },
  { label: 'Deputy', of: 'deputy' },
  { label: 'Ready by', of: 'ready_by' },
  { label: 'If late', of: 'if_late' },
]

/**
 * Who owns the morning, read only, from `job_card` of GET /controls: the owner, the deputy, the time it must be ready by and what happens if it is late.
 * A blank line is "not set", never a name the page made up. A card the server could not read says so in its sentence, in its place.
 */
export function JobCardPart({ card, problems }: { card: JobCard | null; problems: readonly Problem[] }) {
  return (
    <Part title={JOB_CARD}>
      {card === null
        ? <Unread part="job_card" problems={problems} />
        : (
          <dl className="dx-card-lines">
            {LINES.map(({ label, of }) => (
              <div key={of}>
                <dt>{label}</dt>
                <dd><EmptyOr text={card[of]} word="not set" /></dd>
              </div>
            ))}
          </dl>
        )}
    </Part>
  )
}
