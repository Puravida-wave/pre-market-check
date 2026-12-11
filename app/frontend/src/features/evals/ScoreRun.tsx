import { SCORE_OF_AN_EARLIER_RUN } from './evalsWords'
import type { Evals } from './queries'

/**
 * Which run the score is of, in the server's one sentence, as given. A score of an earlier run than the one on record (`current` false) says so first, in
 * bold, as the number check says that it is out of date: one way. When the server cannot tell (`current` null), its sentence stands alone.
 */
export function ScoreRun({ score }: { score: NonNullable<Evals['score']> }) {
  return score.current === false ? <p><b>{SCORE_OF_AN_EARLIER_RUN}</b> {score.sentence}</p> : <p>{score.sentence}</p>
}
