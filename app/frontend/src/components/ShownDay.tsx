import { useState } from 'react'
import type { DayInfo } from '../api/meta'
import { DetailFields, type DetailField } from './DetailFields'
import { DetailPanel } from './DetailPanel'

/** What a day says of itself, in words: what it is about, its trading date and whether it has run. A part the server gave none of is said so, never blank. */
export const dayFields = (day: DayInfo): DetailField[] => [
  { label: 'About', words: day.about ?? 'A day of the desk' },
  { label: 'Trading date', words: day.trading_date ?? 'Not given' },
  { label: 'Run', words: day.has_run ? 'Has run' : 'Not run yet' },
]

/**
 * The row of the day every screen shows now. There is nothing to switch to, so its name opens the day in the panel on the right, as the row of any
 * other table does, and says that it is the day shown.
 */
export function ShownDay({ day }: { day: DayInfo }) {
  const [open, setOpen] = useState(false)
  return (
    <>
      <button type="button" className="dx-link-button dx-row-stretch" onClick={() => setOpen(true)}>{day.name}</button>
      {' '}
      <span className="dx-meta">shown now</span>
      <DetailPanel open={open} title={day.name} onClose={() => setOpen(false)}>
        <DetailFields fields={dayFields(day)} />
        <p>It is the day every screen shows now.</p>
      </DetailPanel>
    </>
  )
}
