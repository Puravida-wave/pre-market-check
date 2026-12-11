import { useId } from 'react'
import type { Running } from '../../../api/live'
import { ToolProgress } from '../../tools/ToolProgress'
import { RunningRow } from './RunningRow'

/**
 * What runs now, one row for each process, over the lines, and under them what a Stop said (the block every card that stops something has). Nothing is
 * drawn when nothing runs. `read` says which read of the server the rows are from.
 */
export function RunningNow({ running, read }: { running: readonly Running[]; read: number }) {
  const heading = useId()
  if (running.length === 0) return null
  return (
    <section className="dx-live-now" aria-labelledby={heading}>
      <p className="dx-live-eyebrow" id={heading}>Running now</p>
      <ul className="dx-live-list">
        {running.map((one) => <RunningRow key={one.process} running={one} read={read} />)}
      </ul>
      <ToolProgress tools={['stop', 'scheduler']} />
    </section>
  )
}
