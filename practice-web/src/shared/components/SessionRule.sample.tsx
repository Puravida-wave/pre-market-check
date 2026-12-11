import { SessionRule } from './PathReport'
import { PATH_EXAMPLE } from './pathExample'

/** Copy this: which session the path check read, and the rule that chose it. */
export function SessionRuleSample() {
  return <SessionRule path={PATH_EXAMPLE} />
}
