import { SessionLine } from './PathReport'
import { PATH_EXAMPLE } from './pathExample'

/** Copy this: the session the path check read: when, how many calls, and which log lines. */
export function SessionLineSample() {
  return <SessionLine path={PATH_EXAMPLE} />
}
