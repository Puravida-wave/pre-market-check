import { PathReport } from './PathReport'
import { PATH_EXAMPLE } from './pathExample'

/** Copy this: what the path check found, line by line, with the near misses and the budget. */
export function PathReportSample() {
  return <PathReport path={PATH_EXAMPLE} />
}
