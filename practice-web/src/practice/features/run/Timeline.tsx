import { Icon } from '../../../shared/ui/Icon'
import { StatusBadge } from '../../../shared/components/Pills'
import { WHO_DOES, WHO_LABEL } from '../../../shared/lib/steps'
import type { RunState } from '../../../shared/api/types'
import type { FileTarget } from '../files/FilesTab'
import { StepDetails } from './StepDetails'
import type { TimelineGroup, TimelineRow } from './timelineModel'

/** A step that failed, is out of date, or waits for a person, is the one to look at: it opens by itself. */
const opensByItself =(row: TimelineRow): boolean => row.status === 'failed' || row.status === 'waiting' || row.status === 'out_of_date'

interface Props {
  groups: TimelineGroup[]
  run: RunState | null
  day: string
  /** Rows the person opened or closed. A row not in here follows `opensByItself`. */
  opened: Record<number, boolean>
  onToggle: (n: number, open: boolean) => void
  onOpenFile: (target: FileTarget) => void
  onReview: () => void
}

/** The run as a vertical timeline: one row per step, under the three headings of the deck. */
export function Timeline({ groups, run, day, opened, onToggle, onOpenFile, onReview }: Props) {
  return (
    <div className="timeline">
      {groups.map((group) => (
        <section key={group.id} aria-label={group.title}>
          <h3 className="tl-group">{group.title}</h3>
          <ol className="tl-rows">
            {group.rows.map((row) => {
              const open = opened[row.n] ?? opensByItself(row)
              return (
                <li key={row.n} id={`step-${row.n}`} className="tl-row" data-status={row.status} data-who={row.who}>
                  <button type="button" className="tl-head" aria-expanded={open} aria-controls={`step-${row.n}-body`} onClick={() => onToggle(row.n, !open)}>
                    <i className="who-dot" data-who={row.who} title={WHO_DOES[row.who]} />
                    <span className="sr-only">{WHO_LABEL[row.who]} does step {row.n}. </span>
                    <span className="tl-text">
                      <span className="tl-name"><b>{row.title}</b><span className="tl-actor" aria-hidden="true">{WHO_LABEL[row.who]}</span></span>
                      {row.result && <span className="tl-result">{row.result}</span>}
                    </span>
                    <StatusBadge status={row.status} />
                    <Icon name={open ? 'chevron-down' : 'chevron-right'} />
                  </button>
                  {open && (
                    <div className="tl-body" id={`step-${row.n}-body`}>
                      <StepDetails row={row} run={run} day={day} onOpenFile={onOpenFile} onReview={onReview} />
                    </div>
                  )}
                </li>
              )
            })}
          </ol>
        </section>
      ))}
    </div>
  )
}
