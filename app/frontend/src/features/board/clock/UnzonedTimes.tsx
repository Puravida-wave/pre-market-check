import { plural } from '@shared/lib/format'
import { DataTable } from '../../../components/DataTable'
import type { OverviewClock } from '../types'

type Unzoned = NonNullable<OverviewClock['unzoned']>[number]

/**
 * The times in the day's files written with no time zone, with the server's count of them: listed, never taken as UTC and never placed on a lane. A
 * report that could not be made has its sentence with the clock's.
 */
export function UnzonedTimes({ clock }: { clock: OverviewClock }) {
  const { unzoned, unzoned_total: total } = clock
  if (unzoned === null || total === 0) return null
  return (
    <div className="dx-unzoned">
      <p><b>{total === null ? 'Times' : plural(total, 'time')} with no time zone</b> in the day&apos;s files. None is placed on the clock.</p>
      <DataTable<Unzoned>
        rows={unzoned}
        keyOf={(one) => `${one.file}:${one.line}:${one.column}`}
        opens={{ title: (one) => `${one.file}, line ${one.line}` }}
        columns={[
          { head: 'File', cell: (one) => one.file },
          { head: 'Line', cell: (one) => one.line },
          { head: 'Column', cell: (one) => one.column },
          { head: 'Value', cell: (one) => one.value },
        ]}
      />
    </div>
  )
}
