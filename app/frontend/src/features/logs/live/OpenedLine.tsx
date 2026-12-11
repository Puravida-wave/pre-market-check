import type { LiveLine } from '../../../api/live'
import { useLogs } from '../../../api/logs'
import { useOpenDay } from '../../../api/meta'
import { DetailPanel } from '../../../components/DetailPanel'
import { ReadingLine } from '../../../components/ReadingLine'
import { datesOf } from '../../../lib/logRows'
import { LineAlone } from './LineAlone'
import { LineFacts } from './LineFacts'

interface OpenedLineProps {
  line: LiveLine
  open: boolean
  onClose: () => void
}

/**
 * The line that was opened, in the page's panel on the right: its words are the panel's title, and under it what the day's log holds of it, as the Logs
 * screen's own read gives it (read only when a line is opened), in the layout the other panels use. The row is the one that has the line's key (`ref`).
 * A line whose key no row has, as a call is until the record of its run names the run, says when and who, and that the log holds no more.
 * It stays drawn after it is closed, so that the keyboard goes back to the line that opened it, and opening the row in its source closes the
 * panel first: nothing opens inside what opened.
 */
export function OpenedLine({ line, open, onClose }: OpenedLineProps) {
  const day = useOpenDay()
  const logs = useLogs('newest')
  const row = logs.data === undefined ? null : logs.data.timeline.find((one) => one.ref === line.ref) ?? null
  return (
    <DetailPanel open={open} title={line.text} onClose={onClose}>
      <ReadingLine query={logs} what="the day's log" />
      {logs.data !== undefined && (row === null
        ? <LineAlone line={line} />
        : <LineFacts row={row} day={day} dated={datesOf(logs.data.timeline).length > 1} before={onClose} />)}
    </DetailPanel>
  )
}
