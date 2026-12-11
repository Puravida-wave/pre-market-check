import { useMorning } from '../../api/morning'
import { Part } from '../../components/Part'
import { ReadingLine } from '../../components/ReadingLine'

/**
 * Why nothing is on file, when nothing is: the server's own words for the agents (`agent.reason`), which the morning holds. A day on which the agents have
 * not started has no draft to decide, and the record is empty for that reason; the screen never leaves the emptiness as a bare "nothing". While the morning
 * is read, and when it could not be, the line says so in the server's sentence.
 */
export function NothingOnFile() {
  const morning = useMorning()
  return (
    <Part title="Nothing on file">
      {morning.data === undefined ? <ReadingLine query={morning} what="the agents' status" /> : <p>{morning.data.agent.reason}</p>}
    </Part>
  )
}
