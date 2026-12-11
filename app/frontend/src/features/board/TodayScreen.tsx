import { QueryScreen } from '../../components/QueryScreen'
import { NoRun } from '../tools/NoRun'
import { useBoard, type Reading } from './queries'
import { TodayBody } from './TodayBody'
import type { Board } from './types'

/** The one sentence the screen starts with: the server's own for the day, whole, or the server's message when there is no run. */
const sentenceOf = (reading: Reading<Board>): string => (reading.kind === 'no_run' ? reading.message : reading.answer.answer)

/**
 * Can I trade each market at its open? The server answers it in a sentence and Today says it first, as it came. Under it, how fresh the data is, one
 * table of the markets in the order they open, what needs you, and each market's clock. A day with no run says so in the server's words, with the one
 * button that runs the checks.
 */
export function TodayScreen() {
  const board = useBoard()
  return (
    <QueryScreen query={board} what="The board" title="Today" answer={sentenceOf}>
      {(reading) => (reading.kind === 'no_run' ? <NoRun /> : <TodayBody board={reading.answer} />)}
    </QueryScreen>
  )
}
