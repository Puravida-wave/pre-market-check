import { StopHolds } from './PathReport'
import { PATH_EXAMPLE } from './pathExample'

/** Copy this: that the stop check held the run. It draws nothing when it did not. */
export function StopHoldsSample() {
  return <StopHolds path={{ ...PATH_EXAMPLE, stop_holds: 2 }} />
}
