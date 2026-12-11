import { hhmm } from '@shared/lib/clock'
import type { Morning } from '../../../api/morning'
import { MorningStep } from './MorningStep'

/** Where the checks stand: done at a time, done with no time recorded, or not run. Their button is the one beside the line of how fresh the data is. */
function checksWords(run: Morning['run']): string {
  if (run === null) return 'Not run. Press Run the checks above.'
  return run.started_at === null ? 'Done. The time was not recorded.' : `Done at ${hhmm(run.started_at)}.`
}

/** The first step: the checks. It has no button of its own: Run the checks stands above, once, and this step says where the checks are. */
export function ChecksStep({ run, now }: { run: Morning['run']; now: boolean }) {
  return <MorningStep name="Checks" now={now} status={checksWords(run)} />
}
