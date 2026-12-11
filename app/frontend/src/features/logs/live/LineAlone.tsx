import type { LiveLine } from '../../../api/live'
import { DetailFields } from '../../../components/DetailFields'
import { Said } from '../../../components/Said'
import { rowTime } from '../../../lib/logRows'

/** What the panel says of a line whose key no row of the day's log has: when and who, as the live log says them, and that the log holds no more of it. */
export function LineAlone({ line }: { line: LiveLine }) {
  return (
    <>
      <DetailFields fields={[{ label: 'When', words: <Said words={rowTime(line.at)} /> }, { label: 'Who', words: <Said words={line.who} /> }]} />
      <p className="dx-none">The day&apos;s log holds no more of this line.</p>
    </>
  )
}
