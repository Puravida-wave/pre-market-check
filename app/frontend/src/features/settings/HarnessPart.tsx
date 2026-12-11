import { Icon } from '@shared/ui/Icon'
import { RecordPart } from '../../components/RecordPart'
import type { Problem } from '../../lib/problems'
import { heldByWords } from './settingsWords'
import type { Wall } from './types'

/**
 * The walls of the agent's harness, each as it stands now: what it holds, whether it holds, what holds it, and the server's sentence, which for a wall
 * that is down says what is wrong and what to do. The key the server keeps a wall under is never a word of the page.
 */
export function HarnessPart({ harness, problems }: { harness: readonly Wall[] | null; problems: readonly Problem[] }) {
  return (
    <RecordPart<Wall>
      title="The harness"
      part="harness"
      rows={harness}
      none="The server listed no wall."
      problems={problems}
      note="Each wall is checked as it stands now. No model is started to check it."
      keyOf={(wall) => wall.part}
      opens={{ title: (wall) => wall.holds }}
      columns={[
        { head: 'Wall', names: true, cell: (wall) => wall.holds },
        {
          head: 'Now',
          cell: (wall) => (
            <span className="dx-wall" data-ok={wall.ok}>
              <Icon name={wall.ok ? 'check-circle' : 'x-circle'} aria-hidden="true" />{wall.ok ? 'Holds' : 'Down'}
            </span>
          ),
        },
        { head: 'Held by', cell: (wall) => heldByWords(wall.held_by) },
        { head: 'As it stands', cell: (wall) => wall.sentence },
      ]}
    />
  )
}
