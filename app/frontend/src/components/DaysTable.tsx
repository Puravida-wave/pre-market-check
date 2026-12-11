import { useMeta, useOpenDay, type DayInfo } from '../api/meta'
import { pickDay } from '../lib/day'
import { Part } from './Part'
import { RecordPart } from './RecordPart'
import { ShownDay } from './ShownDay'

const NOTE = 'A click opens a day: every screen then shows it.'

interface DaysTableProps {
  /** Said after a day is opened, by the place that lists the days in a panel, to close it. */
  onPicked?: () => void
  /** The list is in the panel on the right: the day shown now is then only marked, as nothing opens inside a panel. */
  inPanel?: true
}

/**
 * Every day under inputs/, as GET /meta lists them: its name, what it is about, its trading date and whether it has run. A click on a day opens it, by
 * the address: every screen then shows it. The day shown now says so. This is the one list of the days: Settings shows it on the page, and the bar shows
 * it in the panel on the right.
 */
export function DaysTable({ onPicked, inPanel }: DaysTableProps) {
  const meta = useMeta()
  const open = useOpenDay()
  if (meta.data === undefined) {
    return (
      <Part title="Days" note={NOTE}>
        <p className="dx-none">{meta.isError ? `The days could not be read. ${meta.error.message}` : 'The days are being read.'}</p>
      </Part>
    )
  }
  const opens = (day: DayInfo) => {
    pickDay(day.name)
    onPicked?.()
  }
  return (
    <RecordPart<DayInfo>
      title="Days"
      part="days"
      rows={meta.data.days}
      none="The server listed no day."
      problems={meta.data.problems}
      note={NOTE}
      keyOf={(day) => day.name}
      columns={[
        {
          head: 'Day',
          names: true,
          cell: (day) => {
            if (day.name !== open) {
              return (
                <button type="button" className="dx-link-button dx-row-stretch" aria-label={`Open the day ${day.name}`} onClick={() => opens(day)}>
                  {day.name}
                </button>
              )
            }
            return inPanel === undefined ? <ShownDay day={day} /> : <>{day.name} <span className="dx-meta">shown now</span></>
          },
        },
        { head: 'About', cell: (day) => day.about ?? 'A day of the desk' },
        { head: 'Trading date', oneLine: true, cell: (day) => day.trading_date ?? 'Not given' },
        { head: 'Run', oneLine: true, cell: (day) => (day.has_run ? 'Has run' : 'Not run yet') },
      ]}
    />
  )
}
