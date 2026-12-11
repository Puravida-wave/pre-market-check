import { Labelled } from '../../../shared/components/Term'
import type { Entry } from '../../../shared/lib/glossary'
import type { Chip } from '../../happened/types'

/** A status chip: a coloured dot and a word, so colour is never the only signal. */
export function Tag({ chip, trace }: { chip: Chip; trace?: Entry }) {
  return (
    <span className="tag" data-tone={chip.tone}>
      <i aria-hidden="true" />
      <Labelled label={chip.label} trace={trace} />
    </span>
  )
}
