import { NearMisses } from './PathReport'
import { PATH_EXAMPLE } from './pathExample'

/** Copy this: the calls the guard stopped, each with its reason and who made it. */
export function NearMissesSample() {
  return <NearMisses calls={PATH_EXAMPLE.blocked_calls} />
}
