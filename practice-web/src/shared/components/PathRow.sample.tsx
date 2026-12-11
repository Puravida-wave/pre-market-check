import { PathRow } from './PathReport'
import { PATH_EXAMPLE } from './pathExample'

/** Copy this: one check of the path, with the log lines it rests on behind a button. */
export function PathRowSample() {
  return <ul><li><PathRow c={PATH_EXAMPLE.checks[0]} /></li></ul>
}
