import type { Process } from '../../api/processes'
import { ProcessState } from '../../components/ProcessState'
import '../../components/table.css'
import { metaWords } from '../../lib/processWords'
import './processes.css'

interface ProcessListProps {
  processes: readonly Process[]
  onPick: (id: string) => void
  /** The process the person has just come back from: the keyboard goes to it. */
  cameFrom: string | null
}

/**
 * The processes in the order the server gave them, newest first: each is one button over its whole item, with its title, its state in a word, who
 * started it, when, the seconds the server counted and the server's sentence. Pressing it opens the process in the same panel.
 */
export function ProcessList({ processes, onPick, cameFrom }: ProcessListProps) {
  return (
    <ul className="dx-procs">
      {processes.map((process) => (
        <li key={process.id}>
          <button type="button" className="dx-row-open dx-row-stretch" autoFocus={process.id === cameFrom} onClick={() => onPick(process.id)}>
            <span className="dx-proc-top"><b>{process.title}</b><ProcessState state={process.state} /></span>
            <span className="dx-meta">{metaWords(process)}</span>
            <span>{process.sentence}</span>
          </button>
        </li>
      ))}
    </ul>
  )
}
